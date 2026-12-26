"""Held-out profile and measurement mutations cannot inherit a passing verdict."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "src"))
from foundation import Blocked
from coverage_profile import grade, measurement_statuses, parse


class CoverageProfileTests(unittest.TestCase):
    def setUp(self):
        self.contracts = {"net-reconciliation": {
            "requirement": "composition-accounting", "scope": "Opening and closing ledger snapshots.",
            "roles": {"opening": ["balance-opening"], "closing": ["balance-closing", "liability-closing"]}}}
        self.complete = {key: "satisfied" for key in ("balance-opening","balance-closing","liability-closing")}

    def test_fresh_status_and_substitution_controls(self):
        for changed, expected in (
                ({}, "satisfied"),
                ({"balance-opening": "not_applicable"}, "insufficient_evidence"),
                ({"balance-opening": "unsupported"}, "insufficient_evidence"),
                ({"balance-opening": "incomplete"}, "insufficient_evidence"),
                ({"balance-opening": "violation"}, "insufficient_evidence"),
                ({"balance-opening": "violated"}, "violated"),
                ({"balance-opening": "violated", "balance-closing": "not_applicable"}, "violated")):
            with self.subTest(changed=changed):
                self.assertEqual(grade(self.contracts, self.complete | changed)["net-reconciliation"]["verdict"],expected)
        readings = dict(self.complete)
        del readings["balance-opening"]
        readings["balance-unrelated"] = "satisfied"
        row = grade(self.contracts, readings)["net-reconciliation"]
        self.assertEqual(row["verdict"], "insufficient_evidence")
        self.assertEqual(row["roles"]["opening"]["checks"], {"balance-opening": "missing"})

    def test_failed_recorder_control_invalidates_measured_claims_only_for_its_package(self):
        rows = [
            {"id":"shape", "package":"first", "purpose":"recorder_control", "status":"violated"},
            {"id":"a", "package":"first", "purpose":"assessment", "status":"satisfied"},
            {"id":"b", "package":"second", "purpose":"assessment", "status":"satisfied"},
        ]
        self.assertEqual(measurement_statuses(rows),{"a":"recorder_control_unverified","b":"satisfied"})

    def test_recorder_imposter_cannot_supply_required_role(self):
        profile = {"schema":1,"description":"Explicit scenarios.","assertion_plan":{},"obligations":self.contracts}
        rows = [{"id":check,"requirement":"composition-accounting","purpose":"assessment"} for check in self.complete]
        self.assertEqual(parse(profile,{"checks":rows}),self.contracts)
        rows[0]["purpose"] = "recorder_control"
        with self.assertRaisesRegex(Blocked, "coverage_check_not_uniquely_bound"):
            parse(profile,{"checks":rows})
        rows[0]["purpose"] = "assessment"
        self.contracts["net-reconciliation"]["roles"]["closing"].append("balance-opening")
        with self.assertRaisesRegex(Blocked, "coverage_check_not_uniquely_bound"):
            parse(profile,{"checks":rows})


if __name__ == "__main__":
    unittest.main()
