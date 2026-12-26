"""Distinguish a malformed mutation receipt from a failed labeled control."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from foundation import Blocked
from payout_assurance import FIXTURE_PIN, compare, labels


class PayoutAssuranceTests(unittest.TestCase):
    def setUp(self):
        self.expected = labels(Path(__file__).resolve().parents[1])
        controls = self.expected["controls"]
        checks = [
            {"case": case,
             "source_sha256": FIXTURE_PIN if case == "original" else sha256(case.encode("ascii")).hexdigest(),
             "aggregate_failures": int(not row["aggregate_passed"]), "priority_passed": row["priority_passed"],
             "exact_mismatches": row["exact_mismatches"], "first_divergence": row["first_divergence"]}
            for case, row in controls.items()
        ]
        self.observation = {
            "domain": {key: self.expected[key]
                       for key in ("min_budget", "max_budget", "min_claim", "max_claim", "claim_count")},
            "source_sha256": FIXTURE_PIN, "input_count": self.expected["input_count"], "checks": checks,
        }

    def test_equivalent_control_rejected_when_the_suite_flags_it(self):
        (equivalent,) = (row for row in self.observation["checks"] if row["case"] == "equivalent-cap")
        equivalent["priority_passed"] = False
        grade = compare(self.observation, self.expected)
        self.assertEqual(grade["status"], "mismatch")
        self.assertFalse(grade["checks"]["equivalent-cap"])
        self.assertEqual(grade["observable_mutants"], 3)
        self.assertEqual(grade["equivalent_in_domain"], 1)

    def test_duplicate_case_cannot_fill_multiple_observation_slots(self):
        self.observation["checks"].append(dict(self.observation["checks"][0]))
        with self.assertRaisesRegex(Blocked, "payout_mutation_cases_mismatch"):
            compare(self.observation, self.expected)
