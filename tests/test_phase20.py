"""Regression checks for streaming, evidence validation and durable export."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assessment
import chat_stream
import evidence_assurance as assurance
import evidence_calibration as calibration
from foundation import Blocked
import live_review as live
from providers import ProviderError


def frame(packet):
    return b"data: " + live.canonical(packet) + b"\r\n\r\n"


def stream(content, cost=0.00002):
    return b"".join((
        b": gateway keepalive\r\n\r\n",
        frame({"choices": [{"index": 0, "delta": {"role": "assistant", "reasoning_content": "ignored"},
                             "finish_reason": None}]}),
        frame({"choices": [{"index": 0, "delta": {"content": content}, "finish_reason": None}]}),
        frame({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        frame({"choices": [], "usage": {"prompt_tokens": 13, "completion_tokens": 8, "cost": cost}}),
        b"data: [DONE]\r\n\r\n",
    ))


def task_and_labels():
    facts = {"E5": {"opening_custody": 1000, "gross_input": 107, "pricing_reserve": 1097,
                   "gross_custody": 1107, "fee": 10}}
    labels = json.loads((ROOT / "tests/labels/p19-evidence-controls.json").read_bytes())["cases"]
    return assurance.task_for(facts, "primary"), labels


class Phase20Tests(unittest.TestCase):
    def test_stream_keeps_content_and_terminal_usage_separately(self):
        data = chat_stream.envelope(stream('{"ready":true}'), live.strict_json, live.canonical)
        receipt = {}
        self.assertEqual(live.unpack_reply("chat", data, billing=receipt), ({"ready": True}, (13, 8)))
        self.assertEqual(receipt["provider_reported_cost_usd"], "2e-05")
        self.assertNotIn(b"reasoning_content", data)

    def test_stream_rejects_truncation_missing_usage_and_tool_calls(self):
        complete = stream('{"ready":true}')
        cases = ((complete.rsplit(b"data: [DONE]", 1)[0], "provider_stream_incomplete"),
                 (stream('{"ready":true}').replace(frame({"choices": [], "usage": {
                     "prompt_tokens": 13, "completion_tokens": 8, "cost": 0.00002}}), b""),
                  "provider_usage_missing"),
                 (frame({"choices": [{"delta": {"tool_calls": [{}]}}]}), "provider_stream_tool_call"),
                 (frame({"error": {"message": "synthetic raw provider text"}}), "provider_stream_error"))
        for raw, code in cases:
            with self.subTest(code=code), self.assertRaisesRegex(ProviderError, "^" + code + "$"):
                chat_stream.envelope(raw, live.strict_json, live.canonical)

    def test_bounded_stream_allows_sse_overhead_beyond_normal_json_limit(self):
        raw = frame({"choices": [], "metadata": "x" * 50_000}) * 2 + stream('{"ready":true}')
        self.assertGreater(len(raw), live.BODY_LIMIT)
        profile = assurance.ROLES["primary"]
        with patch("live_review.http.client.HTTPSConnection") as factory:
            connection = factory.return_value
            response = connection.getresponse.return_value
            response.status = 200
            response.getheader.return_value = "text/event-stream; charset=utf-8"
            response.read1.side_effect = [raw[i:i+4096] for i in range(0, len(raw), 4096)] + [b""]
            self.assertEqual(live.send(profile, "local-test-key", b"{}"), ({"ready": True}, (13, 8)))
            connection.close.assert_called_once()

    def test_diagnostic_classifies_upstream_400_without_forwarding_error_text(self):
        raw = b'{"error":{"type":"upstream_error","message":"synthetic private provider text"}}'
        self.assertEqual(live.http_error(400, raw), "provider_upstream_rejected")
        self.assertEqual(live.http_error(400, b'{}'), "provider_bad_request")

    def test_correct_citation_does_not_admit_false_accounting_claim(self):
        task, labels = task_and_labels()
        rows = [{"claim": claim, "verdict": verdict, "ref": ref} for claim, (verdict, ref) in labels.items()]
        rows[-1]["verdict"] = "supported"
        numeric = {"priced_reserve_increase": 97, "gross_custody_increase": 97,
                   "fee": 10, "gross_custody_close": 1097}
        reply = {"id": task["id"], "items": rows, "accounting": numeric}
        result = assurance.grade(task, reply, labels)
        weighted = result["items"][-1]
        self.assertTrue(weighted["citation_correct"])
        self.assertFalse(weighted["admitted_as_supported"])
        self.assertFalse(weighted["numeric_evidence_verified"])
        self.assertEqual(result["accounting_fields_correct"], 2)

    def test_cancellation_consumes_the_plan_and_never_switches_keys(self):
        task, labels = task_and_labels()
        plan, _ = assurance.plan_for(task)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "runs").mkdir()
            def loader(_path, slots):
                return {slots[0]: "local-test-key"}
            calls = []
            def interrupted(*args, **kwargs):
                calls.append(True)
                raise KeyboardInterrupt
            with self.assertRaisesRegex(ProviderError, "^provider_cancelled$"):
                assurance.run(root, task, labels, plan["approval_sha256"], unknown_primary=True,
                              loader=loader, transport=interrupted)
            with self.assertRaisesRegex(ProviderError, "^approval_already_used$"):
                assurance.run(root, task, labels, plan["approval_sha256"], unknown_primary=True,
                              loader=loader, transport=interrupted)
            self.assertEqual(calls, [True])
            with closing(sqlite3.connect(root / "runs/ai-spend.sqlite3")) as db:
                self.assertEqual(db.execute("SELECT state FROM reservation").fetchone()[0],
                                 "cancelled_after_start")

    def test_atomic_export_is_idempotent_and_preserves_a_conflict(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "runs").mkdir()
            job = "a" * 32
            record = {"artifact_verified": True, "artifact": {"value": 19}}
            with ThreadPoolExecutor(2) as workers:
                filenames = [future.result() for future in (
                    workers.submit(assessment.publish_export, root, job, record),
                    workers.submit(assessment.publish_export, root, job, record),
                )]
            self.assertEqual(filenames[0], filenames[1])
            self.assertEqual(json.loads(filenames[0].read_bytes()), record)
            with self.assertRaises(Blocked):
                assessment.publish_export(root, job, dict(record, artifact={"value": 20}))
            self.assertEqual(json.loads(filenames[0].read_bytes()), record)
            self.assertEqual(list(filenames[0].parent.iterdir()), [filenames[0]])


if __name__ == "__main__":
    unittest.main()
