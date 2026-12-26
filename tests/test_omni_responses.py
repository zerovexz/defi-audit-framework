"""Offline protocol, exact-origin and approval tests for the Omni route."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import live_review as live
import omni_probe
import omni_settings as omni
from providers import ProviderError


def frame(packet):
    return b"data: " + live.canonical(packet) + b"\r\n\r\n"


def response(status="completed", model=omni.MODEL):
    return {"status": status, "model": model, "usage": {"input_tokens": 15, "output_tokens": 7},
            "output": [{"type": "reasoning", "summary": []},
                       {"type": "message", "role": "assistant", "status": "completed",
                        "content": [{"type": "output_text", "text": "BENCH OK"}]}]}


class OmniResponsesTests(unittest.TestCase):
    def send(self, raw):
        profile = omni.configuration(unpriced_probe=True)["providers"][0]
        with patch("live_review.http.client.HTTPSConnection") as factory:
            source = factory.return_value.getresponse.return_value
            source.status = 200
            source.getheader.return_value = "text/event-stream; charset=utf-8"
            source.read1.side_effect = [raw, b""]
            result = live.send(profile, "local-test-key", b"{}", text_reply=True)
            sent = factory.return_value.request.call_args
            self.assertEqual(sent.args[:2], ("POST", "/v1/responses"))
            self.assertEqual(sent.args[3]["Accept"], "text/event-stream")
            return result

    def test_completed_stream_returns_only_final_text_and_usage(self):
        items = [b": keepalive\r\n\r\n",
                 frame({"type": "response.output_text.delta", "output_index": 1, "content_index": 0,
                        "delta": "BENCH "}),
                 frame({"type": "response.output_text.delta", "output_index": 1, "content_index": 0,
                        "delta": "OK"}),
                 frame({"type": "response.completed", "response": response()})]
        self.assertEqual(self.send(b"".join(items)), ("BENCH OK", (15, 7)))

    def test_partial_or_mismatched_response_does_not_count_as_completed(self):
        cases = [
            (frame({"type": "response.output_text.delta", "output_index": 1, "content_index": 0,
                    "delta": "BENCH OK"}), "provider_stream_incomplete"),
            (frame({"type": "response.completed", "response": response(model="other")}), "provider_model_mismatch"),
            (frame({"type": "response.incomplete", "response": response(status="incomplete")}), "provider_incomplete"),
        ]
        for payload, code in cases:
            with self.subTest(code=code), self.assertRaisesRegex(ProviderError, "^" + code + "$") as caught:
                self.send(payload)
            if code != "provider_stream_incomplete":
                self.assertEqual(caught.exception.usage, (15, 7))

    def test_wrong_origin_rejected_before_connection(self):
        profile = omni.configuration(unpriced_probe=True)["providers"][0]
        profile.update(endpoint="https://invalid.example/v1/responses", credential_origin="https://invalid.example")
        with patch("live_review.http.client.HTTPSConnection") as factory:
            with self.assertRaisesRegex(ProviderError, "^omni_profile_mismatch$"):
                live.send(profile, "local-test-key", b"{}")
            factory.assert_not_called()

    def test_unpriced_plan_requires_explicit_scope_and_has_no_cash_reservation(self):
        config = omni.configuration(unpriced_review=True)
        with self.assertRaisesRegex(ProviderError, "unknown_charge_not_authorized"):
            live.approval_plan(config, "evidence", "packet", False)
        plan = live.approval_plan(config, "evidence", "packet", False, allow_unpriced_omni=True)
        self.assertIsNone(plan["maximum_reserved_microusd"])
        self.assertEqual(plan["calls"][0]["charge_policy"], "explicit_one_request_unverified_charge")
        with patch.dict("os.environ", {"OMNI_SERVICE_TIER": "priority"}):
            config = omni.configuration(unpriced_review=True)
            profile = live.profiles(config, allow_unpriced_omni=True)["primary"]
        request = json.loads(live.request_body(profile, {}))
        self.assertTrue(request["stream"])
        self.assertFalse(request["store"])
        self.assertEqual(request["service_tier"], "priority")
        self.assertEqual(request["model"], omni.MODEL)

    def test_smoke_exact_shape_and_durable_one_request(self):
        plan = omni_probe.plan_and_request()[0]
        calls = []

        def observe(profile, secret, body, *, billing, text_reply):
            calls.append(json.loads(body))
            return "BENCH OK", (12, 3)

        def credential(path, names):
            return {"OMNI_API_KEY": "local-test-key"}

        with tempfile.TemporaryDirectory() as stage:
            root = Path(stage)
            (root / "runs").mkdir()
            result = omni_probe.probe(root, plan["approval_sha256"], transport=observe, load=credential)
            with self.assertRaisesRegex(ProviderError, "^approval_already_used$"):
                omni_probe.probe(root, plan["approval_sha256"], transport=observe, load=credential)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(calls, [{"model": omni.MODEL, "input": "Reply with exactly: BENCH OK",
                                 "max_output_tokens": 16, "store": False, "stream": True}])
