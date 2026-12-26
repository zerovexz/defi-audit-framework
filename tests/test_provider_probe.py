import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import live_review
import provider_probe
import provider_credentials
from providers import ProviderError


class ProbeTests(unittest.TestCase):
    def test_one_request_records_usage_and_cannot_replay(self):
        requests = []
        def fake_send(profile, key, body):
            requests.append((profile, key))
            payload = json.loads(body)
            self.assertEqual(payload["reasoning_effort"], "high")
            self.assertNotIn("max_tokens", payload)
            self.assertNotIn("secret", payload["messages"][0]["content"])
            return {"ready": True}, (22, 7)
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "runs").mkdir()
            options = {"loader": lambda _p, names: {names[0]: "dummy-secret"}, "transport": fake_send}
            result = provider_probe.one_request(root, "boongle", **options)
            self.assertEqual(result["status"], "connected")
            self.assertNotIn("dummy-secret", json.dumps(result))
            with self.assertRaisesRegex(ProviderError, "probe_already_attempted"):
                provider_probe.one_request(root, "boongle", **options)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0][0]["endpoint"], provider_probe.ENDPOINT)

    def test_registries_load_only_requested_local_slots(self):
        with patch.object(provider_credentials, "windows_user_value", return_value="dummy") as lookup:
            found = provider_credentials.provider_secrets(
                Path("no-secret-file"), ["ABL_WORKER1_KEY"], project_loader=lambda _, names: {})
        self.assertEqual(found, {"ABL_WORKER1_KEY": "dummy"})
        lookup.assert_called_once_with("ABL_WORKER1_KEY")

    def test_cannot_send_boongle_as_worker_or_bind_slots_to_another_host(self):
        config, _, _ = provider_probe.plan_for(100000, 200000, 1000)
        config["providers"][0]["role"] = "worker"
        with self.assertRaisesRegex(ProviderError, "boongle_primary_only"):
            live_review.profiles(config)
        p = config["providers"][0]
        p.update(role="primary", credential_names=["ABL_WORKER1_KEY"],
                 endpoint="https://example.org/v1/chat/completions", credential_origin="https://example.org")
        with self.assertRaisesRegex(ProviderError, "abliterator_worker_only"):
            live_review.profiles(config)

    def test_worker_pool_does_not_multiply_unverified_concurrency(self):
        config, _, _ = provider_probe.plan_for(100000, 200000, 1000)
        p = config["providers"][0]
        worker = dict(p, id="abliterator-worker", role="worker", concurrency=3,
                      account="abliterator-workers", endpoint=provider_probe.ABL_ENDPOINT,
                      credential_origin="https://abliterator.ai", model=provider_probe.ABL_MODEL,
                      credential_names=["ABL_WORKER1_KEY", "ABL_WORKER2_KEY"])
        config["providers"].append(worker)
        with self.assertRaisesRegex(ProviderError, "abliterator_account_concurrency_unverified"):
            live_review.profiles(config)
        worker["concurrency"] = 2
        self.assertEqual(live_review.profiles(config)["worker"]["concurrency"], 2)


if __name__ == "__main__":
    unittest.main()
