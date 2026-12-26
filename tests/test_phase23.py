"""Check independent accounting and exact held-out verdict boundaries."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "src")]
import evidence_credit_review as reviewer
import phase23_assurance as assurance
from foundation import Blocked
import relations


class Phase23Tests(unittest.TestCase):
    def setUp(self):
        self.rubric = assurance.labels(ROOT)
        values = assurance.reference(self.rubric["inputs"])
        self.report = {"scope": {"manifest_sha256": self.rubric["fixture_manifest_sha256"]},
                       "status": "completed", "artifact_verified": True,
                       "property_results": [{"property": key, "expected": value, "observed": value,
                                             "evidence_kind": "implementation_observation"}
                                            for key, value in values.items()]}

    def test_specification_mistake_and_bad_measurement_are_reported_separately(self):
        values = {row["property"]: row for row in self.report["property_results"]}
        values["F23-OPEN-RESIDUAL"]["expected"] = 115
        values["F23-FINAL-RESIDUAL"]["observed"] = 57
        values["F23-NO-EXCESS-CASH"]["evidence_kind"] = "unmeasured"
        got = assurance.evaluate(self.report, self.rubric)
        self.assertEqual(got["specification_errors"], ["F23-OPEN-RESIDUAL"])
        self.assertEqual(got["incorrect"], ["F23-FINAL-RESIDUAL"])
        self.assertEqual(got["incomplete"], ["F23-NO-EXCESS-CASH"])
        self.assertEqual(len(got["unsupported"]), 4)

    def test_supplemental_observations_do_not_claim_catalog_coverage(self):
        spec = json.loads((ROOT / "assessments/p23-credit-recovery/specification.json").read_bytes())
        self.assertEqual(sum(row["requirement"] is None for row in relations.validate(spec)["checks"]), 13)
        spec["schema"] = 8
        with self.assertRaises(Blocked):
            relations.validate(spec)

    def test_correct_numbers_and_citation_do_not_rescue_wrong_ledger_claim(self):
        labels = json.loads((ROOT / "tests/labels/p23-review.json").read_bytes())
        task = {"id": "test", "facts": {"E2": {"principal_before_chargeoff": 120,
                                              "cash_before_reserve": 80, "cash_after_reserve": 115,
                                              "uncovered_after_reserve": 85},
                                      "E3": {"cash_after_recovery": 142, "uncovered_after_recovery": 58}}}
        reply = {"id": task["id"], "accounting": labels["witness"],
                 "items": [{"claim": claim, "verdict": verdict, "ref": ref}
                           for claim, (verdict, ref) in labels["cases"].items()]}
        self.assertTrue(reviewer.grade(task, reply, labels)["named_ledgers_distinguished"])
        reply["items"][1]["verdict"] = "supported"
        result = reviewer.grade(task, reply, labels)
        self.assertFalse(result["named_ledgers_distinguished"])
        self.assertEqual(result["verdicts_correct"], 6)
        self.assertEqual(result["citations_correct"], 7)
        self.assertEqual(result["accounting_fields_correct"], 4)


if __name__ == "__main__":
    unittest.main()
