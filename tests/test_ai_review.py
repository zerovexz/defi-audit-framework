import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import ai_review as ai
import live_review as live
from providers import ProviderError


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / ai.CONFIG).read_bytes())
        self.facts = {
            "E1": {"property": "VLT-001", "control": "floor", "expected": 1, "observed": 1},
            "E2": {"property": "VLT-001", "control": "ceiling", "expected": 1, "observed": 2},
            "E3": {"property": "VLT-002", "control": "floor", "outcome": "pass"},
            "E4": {"property": "VLT-002", "control": "ceiling", "outcome": "pass"},
        }

    def plan(self, worker=False, evidence="a" * 64):
        return ai.review_plan(self.config, evidence, self.facts, worker)

    def test_primary_receives_worker_and_rejects_overclaim(self):
        def responder(role, assignment):
            if role == "primary":
                items = assignment["worker_review"]["items"]
                self.assertEqual(items[-1]["grounding"], "unsupported")
            return ai.mock_response(assignment, role == "worker")
        result = ai.review(self.facts, responder)
        self.assertEqual(result["primary_counts"]["grounded"], 5)
        self.assertEqual(result["worker_counts"]["unsupported"], 1)
        self.assertEqual(result["primary"]["items"][-1]["verdict"], "insufficient")
        self.assertEqual(result["primary"]["items"][1]["verdict"], "contradicted")

    def test_valid_but_wrong_primary_claim_is_never_promoted(self):
        result = ai.review(self.facts, lambda _, item: ai.mock_response(item, True), with_worker=False)
        self.assertEqual(result["primary_counts"]["unsupported"], 1)

    def test_wrong_assignment_extra_text_and_citation_are_rejected(self):
        assignment = ai.task(self.facts, "worker")
        for field in ("assignment", "text", "citation"):
            result = ai.mock_response(assignment)
            if field == "assignment":
                result["assignment_id"] = "other"
            elif field == "text":
                result["items"][0]["comment"] = "private data canary"
            else:
                result["items"][0]["refs"] = ["E999"]
            with self.subTest(field=field), self.assertRaisesRegex(ProviderError, "invalid_assignment_response"):
                ai.adjudicate(assignment, result)

    def test_worker_failure_is_visible_to_primary(self):
        def responder(role, assignment):
            if role == "worker":
                raise ProviderError("provider_rate_limit")
            self.assertEqual(assignment["worker_review"]["code"], "provider_rate_limit")
            return ai.mock_response(assignment)
        result = ai.review(self.facts, responder)
        self.assertEqual(result["worker"]["status"], "failed")
        self.assertEqual(result["primary"]["status"], "reviewed")

    def test_approval_pins_destination_cost_and_scope(self):
        planned = self.plan(worker=True)
        self.assertEqual(planned["maximum_reserved_microusd"], 29159)
        changed = copy.deepcopy(self.config)
        changed["providers"][0]["endpoint"] = "https://api.openai.com/v1/different"
        other = ai.review_plan(changed, "a" * 64, self.facts, True)
        self.assertNotEqual(planned["approval_sha256"], other["approval_sha256"])
        self.assertNotEqual(planned["approval_sha256"], self.plan(True, "b" * 64)["approval_sha256"])
        with patch.object(ai, "load_selected") as loader:
            with self.assertRaisesRegex(ProviderError, "approval_mismatch"):
                ai.live_flow(changed, other, planned["approval_sha256"], self.facts, ROOT, loader=loader)
            loader.assert_not_called()

    def test_official_key_cannot_follow_a_custom_host(self):
        self.config["providers"][0].update(endpoint="https://example.org/v1/responses",
                                           credential_origin="https://example.org")
        with self.assertRaisesRegex(ProviderError, "credential_issuer_mismatch"):
            self.plan()
        self.config["providers"][0]["credential_names"] = ["CUSTOM_PRIMARY_KEY"]
        self.assertEqual(self.plan()["calls"][0]["endpoint"], "https://example.org/v1/responses")

    def test_live_flow_uses_only_selected_slots_and_no_raw_results(self):
        plan = self.plan(worker=True)
        seen = []

        def loader(path, names):
            self.assertEqual(path.name, "api.env")
            self.assertEqual(set(names), {"OPENAI_API_KEY", "DEEPSEEK_API_KEY"})
            return {"OPENAI_API_KEY": "dummy-primary", "DEEPSEEK_API_KEY": "dummy-worker"}

        def fake_send(profile, key, body):
            seen.append((profile["role"], key))
            packet = json.loads(body)
            data = packet["input"] if profile["api"] == "responses" else packet["messages"][1]["content"]
            for canary in ("dummy-primary", "dummy-worker", "api.env"):
                self.assertNotIn(canary, data)
            return ai.mock_response(json.loads(data)), (300, 128)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "runs").mkdir()
            result = ai.live_flow(self.config, plan, plan["approval_sha256"], self.facts, root,
                                  transport=fake_send, loader=loader)
            with self.assertRaisesRegex(ProviderError, "approval_already_used"):
                ai.live_flow(self.config, plan, plan["approval_sha256"], self.facts, root,
                             transport=fake_send, loader=loader)
        self.assertEqual(seen, [("worker", "dummy-worker"), ("primary", "dummy-primary")])
        self.assertNotIn("dummy-", json.dumps(result))

    def test_account_budget_and_stop_survive_restart(self):
        profile = self.config["providers"][0]
        profile["credential_names"].append("OPENAI_API_KEY_SECOND")
        first = self.plan()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "ledger.sqlite3")
            ledger = live.SpendLedger(path)
            enabled = live.profiles(self.config)
            ticket = ledger.admit(first, first["approval_sha256"], enabled)["primary"]
            ledger.start(ticket, profile)
            ledger.finish(ticket, "provider_auth")
            ledger.db.close()
            ledger = live.SpendLedger(path)
            try:
                other = self.plan(evidence="b" * 64)
                with self.assertRaisesRegex(ProviderError, "account_stopped"):
                    ledger.admit(other, other["approval_sha256"], enabled)
            finally:
                ledger.db.close()

    def test_two_connections_enforce_concurrency_and_exhaustion(self):
        profile = self.config["providers"][0]
        profile.update(max_requests=2, requests_per_minute=2, budget_micros=60000)
        enabled = live.profiles(self.config)
        first, second = self.plan(), self.plan(evidence="b" * 64)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "ledger.sqlite3")
            left = live.SpendLedger(path)
            right = live.SpendLedger(path)
            try:
                one = left.admit(first, first["approval_sha256"], enabled)["primary"]
                two = right.admit(second, second["approval_sha256"], enabled)["primary"]
                left.start(one, profile)
                with self.assertRaisesRegex(ProviderError, "account_concurrency_limit"):
                    right.start(two, profile)
                left.finish(one, "response_received", (300, 60))
                right.start(two, profile)
                right.finish(two, "response_received", (300, 60))
                third = self.plan(evidence="c" * 64)
                with self.assertRaisesRegex(ProviderError, "account_budget_exhausted"):
                    right.admit(third, third["approval_sha256"], enabled)
            finally:
                left.db.close()
                right.db.close()

    def test_http_redirect_is_not_followed_and_errors_are_fixed_codes(self):
        with patch("live_review.http.client.HTTPSConnection") as factory:
            conn = factory.return_value
            response = conn.getresponse.return_value
            response.status = 302
            response.read1.side_effect = [b'{"error":{"message":"private response"}}', b""]
            with self.assertRaisesRegex(ProviderError, "^redirect_denied$"):
                live.send(self.config["providers"][0], "dummy-key", b"{}")
            self.assertEqual(factory.call_count, 1)
            self.assertEqual(conn.request.call_count, 1)
        self.assertEqual(live.http_error(429, b'{"error":{"code":"insufficient_quota"}}'), "provider_quota")
        self.assertEqual(live.http_error(429, b"{}"), "provider_rate_limit")
        self.assertEqual(live.http_error(402, b"{}"), "provider_quota")

    def test_responses_and_chat_envelopes(self):
        response = {"x": "normalized by caller"}
        sample = json.dumps(response)
        self.assertEqual(live.unpack_reply("responses", json.dumps({
            "status": "completed", "usage": {"input_tokens": 1, "output_tokens": 2},
            "output": [{"type": "message", "content": [{"type": "output_text", "text": sample}]}]
        })), (response, (1, 2)))
        self.assertEqual(live.unpack_reply("chat", json.dumps({
            "usage": {"prompt_tokens": 1, "completion_tokens": 2},
            "choices": [{"finish_reason": "stop", "message": {"content": sample}}]
        })), (response, (1, 2)))

    def _multipart_responses(self, parts, deltas=False, perturb=False):
        output, events = [], []
        for index, text in enumerate(parts):
            if text is None:
                output.append({"type": "reasoning"})
                continue
            output.append({"type": "message", "role": "assistant",
                           "content": [{"type": "output_text", "text": text}]})
            if deltas:
                events.append({"type": "response.output_text.delta",
                               "output_index": index, "content_index": 0,
                               "delta": text})
        if perturb:
            events[-1]["delta"] += "x"
        terminal = {"status": "completed", "model": "test-model",
                    "usage": {"input_tokens": 10, "output_tokens": 5},
                    "output": output}
        events.append({"type": "response.completed", "response": terminal})
        data = b"".join(b"data: " + live.canonical(event) + b"\n\n"
                        for event in events)
        value = live.responses_stream.envelope(data, live.strict_json, live.canonical)
        return live.unpack_reply("responses", value, expected_model="test-model")

    def test_responses_multipart_stream(self):
        parts = ["\n", None, '{"ok":', 'true,"count":2}']
        reply, usage = self._multipart_responses(parts, deltas=True)
        self.assertEqual(reply, {"ok": True, "count": 2})
        self.assertEqual(usage, (10, 5))
        with self.assertRaisesRegex(ProviderError, "provider_stream_text_mismatch"):
            self._multipart_responses(parts, deltas=True, perturb=True)

    def test_responses_multipart_terminal_limit(self):
        parts = ['{"x":"' + 'a' * 4090, 'b' * 4095 + '"}']
        self.assertEqual(sum(map(len, parts)), 8193)
        with self.assertRaisesRegex(ProviderError, "response_limit"):
            self._multipart_responses(parts)

    def test_responses_multipart_terminal_multiple_documents(self):
        with self.assertRaisesRegex(ProviderError, "invalid_provider_envelope"):
            self._multipart_responses(['{"a":1}', '{"b":2}'])

if __name__ == "__main__":
    unittest.main()
