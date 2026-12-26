import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evidence_report
import live_review as live
import relay_diagnostic
import review_board as board
from providers import ProviderError


class Phase6Tests(unittest.TestCase):
    def setUp(self):
        self.saved = {"id": "a" * 32, "evidence_hash": "b" * 64, "artifact_verified": True,
                      "artifact": {"observation": {"code": "erc4626_properties_observed", "tools": [
                          {"tool": "forge-erc4626", "observations": {"1": [6, 6], "2": [6, 7],
                                                                  "3": [300, 300], "4": [301, 300]}},
                          {"tool": "hypothesis", "model": {"correct_cases": 160}}]}}}
        self.cards = board.observations(self.saved)

    def test_blind_task_omits_labels_and_primary_grading(self):
        seen = []
        def responder(task, index):
            wire = json.dumps(task)
            for label in ("CorrectSequence", "CallerQuoteControl", "Failure", "outcome", "expected"):
                self.assertNotIn(label, wire)
            return board.mock(self.cards, task, wrong=index == 0), {}
        def primary(task):
            seen.append(task["worker_reports"])
            self.assertNotIn("validation", json.dumps(task))
            return board.mock(self.cards, task), {}
        result = board.review(self.cards, 2, responder, primary_responder=primary)
        self.assertEqual(len(seen[0]), 2)
        self.assertEqual(result["workers"][0]["items"][-1]["validation"], "unsupported")
        self.assertEqual(result["primary"]["items"][-1]["verdict"], "insufficient")
        self.assertEqual(board.review(self.cards, 0, responder)["workers"], [])

    def test_saved_review_is_advisory_and_hash_bound(self):
        result = board.review(self.cards, 1, lambda t, i: (board.mock(self.cards, t), {}))
        result.update(mode="live-worker", review_id="c" * 32, source_run=self.saved["id"],
                      evidence_sha256=self.saved["evidence_hash"])
        envelope = {"sha256": live.digest(result), "report": result}
        combined = evidence_report.combine(self.saved, [envelope])
        self.assertEqual(len(combined["claims"]), 6)
        self.assertFalse(combined["claims"][0]["support"][1]["validated"])
        envelope["report"] = copy.deepcopy(result)
        envelope["report"]["source_run"] = "d" * 32
        with self.assertRaisesRegex(ProviderError, "review_provenance_mismatch"):
            evidence_report.combine(self.saved, [envelope])

    def test_two_worker_plan_uses_unique_reservations_and_persisted_budget(self):
        plan = board.plan_for(self.cards, 2, self.saved["evidence_hash"])
        self.assertEqual(plan["maximum_reserved_microusd"], 1388)
        seen = []
        def transport(profile, key, body):
            request = json.loads(body)
            task = json.loads(request["messages"][1]["content"])
            shape = request["response_format"]["json_schema"]["schema"]
            self.assertEqual(shape["properties"]["id"]["enum"], [task["id"]])
            seen.append(task["actor"])
            self.assertNotIn("dummy-credential", body.decode())
            return board.mock(self.cards, task), (200, 80)
        def loader(path, names):
            return {names[0]: "dummy-credential"}
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "runs").mkdir()
            options = {"loader": loader, "transport": transport}
            result = board.worker_run(root, self.cards, plan, plan["approval_sha256"], **options)
            self.assertEqual(len(result["workers"]), 2)
            with self.assertRaisesRegex(ProviderError, "approval_already_used"):
                board.worker_run(root, self.cards, plan, plan["approval_sha256"], **options)
        self.assertEqual(seen, ["worker-1", "worker-2"])

    def test_guide_probe_strips_provider_options_and_keeps_http_status(self):
        def transport(profile, key, body):
            self.assertEqual(set(json.loads(body)), {"model", "messages"})
            self.assertEqual(profile["api"], "chat_text")
            failure = ProviderError("provider_quota")
            failure.http_status = 429
            raise failure
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "runs").mkdir()
            report = relay_diagnostic.diagnose(root,
                       loader=lambda p, n: {n[0]: "dummy"}, transport=transport)
            self.assertEqual((report["result"], report["http_status"]), ("provider_quota", 429))


if __name__ == "__main__":
    unittest.main()
