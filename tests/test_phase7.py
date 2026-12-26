import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assessment
import knowledge
import live_review
import review_board
from foundation import Blocked
from phase2 import Queue
from providers import ProviderError


class Phase7Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "projects").mkdir()
        shutil.copyfile(ROOT / "projects/lending.json", self.root / "projects/lending.json")
        (self.root / "runs").mkdir()

    def test_project_labels_do_not_grant_new_scope(self):
        scope = assessment.create(self.root, "pilot", "lending")
        self.assertEqual(assessment.load_scope(self.root, "pilot"), scope)
        scope["network"] = True
        path = self.root / "projects/local/pilot.json"
        path.write_text(json.dumps(scope), encoding="utf-8")
        with self.assertRaises(Blocked):
            assessment.load_scope(self.root, "pilot")
        with self.assertRaises(Blocked):
            assessment.project_path(self.root, "../api-env")

    def test_project_binding_survives_queue_reopen(self):
        scope = assessment.create(self.root, "pilot", "lending")
        db = self.root / "runs/queue.sqlite3"
        queue = Queue(db)
        job = queue.submit("vault-lending", "a" * 64,
                           on_create=lambda job_id: assessment.attach_scope(queue, job_id, scope))
        def fail(_job):
            raise Blocked
        with self.assertRaises(Blocked):
            queue.submit("vault-lending", "unused", on_create=fail)
        self.assertEqual(queue.db.execute("SELECT COUNT(*) FROM task").fetchone()[0], 1)
        queue.db.close()
        queue = Queue(db)
        self.addCleanup(queue.db.close)
        result = assessment.report(queue, job)
        self.assertEqual(result["status"], "pending")
        self.assertEqual(result["scope"], scope)
        self.assertEqual(result["ai"]["status"], "skipped")
        other = queue.submit("vault-lending", "b" * 64)
        with self.assertRaises(Blocked):
            assessment.report(queue, other)

    def test_lookup_and_abstention(self):
        questions = {
            "compound lending interest accrual reserve": "compound-iii-audit",
            "aave borrow repay pool": "aave-pool",
            "erc4626 preview redemption shares": "erc4626-standard",
            "owasp scsvs permissions classification": "scsvs",
            "ibc cross chain asset settlement": "ics20",
            "solodit catalog api terms": "solodit-access",
        }
        for question, ident in questions.items():
            with self.subTest(question=question):
                result = knowledge.search(ROOT, question)
                self.assertEqual(result["records"][0]["id"], ident)
                self.assertFalse(result["network"])
        self.assertEqual(knowledge.search(ROOT, "restaurant opening hours")["status"], "no_supported_source")
        self.assertEqual(knowledge.search(ROOT, "pool")["status"], "no_supported_source")

    def test_provider_json_duplicate_fields_and_nonfinite_tokens_rejected(self):
        for value in ('{"id":"a","id":"b"}', '{"score":NaN}', '{"score":Infinity}'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                live_review.strict_json(value)
        envelope = {"usage": {"prompt_tokens": 10, "completion_tokens": 20},
                    "choices": [{"finish_reason": "stop", "message": {"content": '{"id":"a","id":"b"}'}}]}
        with self.assertRaisesRegex(ProviderError, "^invalid_provider_envelope$"):
            live_review.unpack_reply("chat", json.dumps(envelope))

    def test_schema_rejections_are_redacted_and_wrong_conclusions_remain_unsupported(self):
        cards = {"C1": {"left": 6, "right": 6, "relation": "equal"},
                 "C2": {"left": 6, "right": 7, "relation": "equal"},
                 "C3": {"left": 300, "right": 300, "relation": "at_most"},
                 "C4": {"left": 301, "right": 300, "relation": "at_most"}}
        task = review_board.assignment(cards, "worker-1")
        good = review_board.mock(cards, task)
        for mode, issue in (("assignment", "assignment_id_mismatch"), ("claim", "unknown_or_duplicate_claim"),
                            ("reference", "invalid_reference"), ("extra", "wrong_item_shape")):
            bad = copy.deepcopy(good)
            if mode == "assignment":
                bad["id"] = "credential-like-canary"
            elif mode == "claim":
                bad["items"][1]["claim"] = "C1"
            elif mode == "reference":
                bad["items"][1]["refs"] = ["C1", "C2"]
            else:
                bad["items"][0]["unknown"] = "credential-like-canary"
            with self.subTest(mode=mode), self.assertRaisesRegex(ProviderError, "^invalid_blind_reply$") as caught:
                review_board.checked(cards, task, bad)
            self.assertEqual(caught.exception.validation_issue, issue)
        unsupported = review_board.mock(cards, task, wrong=True)
        self.assertEqual(review_board.checked(cards, task, unsupported)[-1]["validation"], "unsupported")


if __name__ == "__main__":
    unittest.main()
