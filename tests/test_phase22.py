"""Focused regressions for the vendor and held-out evidence gates."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evidence_heldout as heldout
from foundation import Blocked
import go_source


class Phase22Tests(unittest.TestCase):
    def test_operator_repin_cannot_admit_modified_pinned_vendor_bytes(self):
        source = "assessments/p22-go-vendor"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture = root / source
            shutil.copytree(ROOT / source, fixture)
            path = fixture / go_source.MANIFEST
            raw = path.read_bytes()
            _, scope = go_source.approve(root, source, hashlib.sha256(raw).hexdigest())
            self.assertEqual(scope["vendored_dependency"]["package"], go_source.VENDOR_PACKAGE)

            target = "vendor/golang.org/x/exp/constraints/constraints.go"
            updated = (fixture / target).read_bytes() + b"\n"
            (fixture / target).write_bytes(updated)
            manifest = json.loads(raw)
            manifest["files"][target] = hashlib.sha256(updated).hexdigest()
            raw = json.dumps(manifest).encode()
            path.write_bytes(raw)
            with self.assertRaises(Blocked):
                go_source.approve(root, source, hashlib.sha256(raw).hexdigest())

    def test_heldout_citation_and_arithmetic_do_not_rescue_wrong_verdict(self):
        facts = {"E2": {"recipient_before": 9, "recipient_after": 46, "reserve_after": 174},
                 "E4": {"outstanding_before_write": 55, "outstanding_after_write": 43}}
        task = heldout.task_for(facts, "primary")
        labels = heldout.rubric(ROOT)
        items = [{"claim": claim, "verdict": verdict, "ref": ref}
                 for claim, (verdict, ref) in labels["cases"].items()]
        reply = {"id": task["id"], "accounting": labels["witness"], "items": items}
        self.assertTrue(heldout.grade(task, reply, labels)["scripted_peer_disagreement_correct"])
        items[-1]["verdict"] = "supported"
        result = heldout.grade(task, reply, labels)
        self.assertEqual(result["verdicts_correct"], 6)
        self.assertEqual(result["citations_correct"], 7)
        self.assertEqual(result["accounting_fields_correct"], 3)
        self.assertFalse(result["scripted_peer_disagreement_correct"])


if __name__ == "__main__":
    unittest.main()
