"""Check model evidence boundaries, raw quantities and workload units."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from foundation import Blocked
import sensitivity_assurance
import verification
import verification_suite
import verification_sources


class MultiSourceTests(unittest.TestCase):
    def test_public_contract_covers_existing_routes_without_expanding_native_admission(self):
        contract = verification_sources.describe()
        self.assertEqual(set(contract['routes']), set(verification_sources.ROUTES))
        self.assertEqual(contract['routes']['native-rust']['evidence_kind'], 'implementation')
        self.assertIn('fixed', contract['routes']['native-rust']['admitted_profile'])
        self.assertIn('case', contract['routes']['vyper']['measurement_fields'])
        self.assertNotIn('case', contract['routes']['solidity']['measurement_fields'])

    def setUp(self):
        self.input_pin, self.manifest, self.job = "c" * 64, "a" * 64, "b" * 32
        self.pack = {"project": "reserve", "manifest_sha256": self.manifest, "input_sha256": self.input_pin,
                     "route": "native-go", "measurements": {"account": {
                         "property": "NATIVE-CONTROL", "origin": "independent_reference", "unit": "reserve-unit",
                         "case": "valid", "metric": "account-0"}}}
        self.tool = {"tool": "native-admitted", "status": "completed", "specification_sha256": self.manifest,
                     "checks": [{"property": "NATIVE-CONTROL", "case": "valid", "observed": {
                         "go": ["committed", [8, 7, 9]], "rust": ["committed", [4, 9, 11]]},
                         "matched": False, "expected": ["committed", [4, 9, 11]]}]}
        self.report = {"status": "completed", "artifact_verified": True,
                       "scope": {"type": "model_suite", "project": "reserve", "network": False,
                                 "native_package": {"sha256": self.manifest, "unit": "reserve-unit"}},
                       "artifact": {"input_sha256": self.input_pin, "observation": {"tools": [self.tool]}}}

    def test_native_uses_each_implementation_observation_and_admitted_units(self):
        self.assertEqual(verification.values(self.report, self.pack)[1]["account"]["value"], 8)
        self.pack["route"] = "native-rust"
        self.assertEqual(verification.values(self.report, self.pack)[1]["account"]["value"], 4)
        self.pack["measurements"]["account"]["unit"] = "asset"
        self.assertEqual(verification.values(self.report, self.pack)[1], {})

    def test_evidence_from_wrong_inputs_or_noncompleted_job_is_not_used(self):
        self.report["artifact"]["input_sha256"] = "d" * 64
        self.assertEqual(verification.values(self.report, self.pack)[0], "unsupported")
        self.report["artifact_verified"] = False
        self.assertEqual(verification.values(self.report, self.pack)[0], "incomplete")

    def test_formal_model_cannot_promote_an_implementation_requirement(self):
        rows = [{"id": "model", "requirement": "ledger", "status": "satisfied",
                 "purpose": "assessment", "evidence_kind": "formal_model"}]
        graded = verification_suite.score({"checks": rows}, {"model": "satisfied"})
        self.assertEqual(graded["verified_assessment_checks"], {})
        self.assertEqual(graded["verified_by_kind"]["formal_model"]["ledger"], ["model"])

    def test_formal_contradiction_is_scored_separately_from_recorder_control(self):
        rows = [{"id": "opposed", "requirement": "ledger", "status": "violated",
                 "purpose": "specification_control", "evidence_kind": "formal_model"}]
        metrics = verification_suite.score({"checks": rows}, {"opposed": "violated"})["metrics"]
        self.assertEqual((metrics["incorrect_specifications_detected"], metrics["recorder_controls_detected"]), (1, 0))

    def test_unrecognized_route_field_is_rejected(self):
        portfolio = {"schema": 2, "description": "Approved local control", "packages": {"reserve": deepcopy(self.pack)},
                     "checks": [{}]}
        portfolio["packages"]["reserve"]["measurements"]["account"]["metric"] = "expected"
        with self.assertRaisesRegex(Blocked, "invalid_route_measurement"):
            verification.validate(portfolio, {"ledger"})

    def test_missing_tool_does_not_inherit_a_package_status(self):
        self.tool["status"] = "unavailable"
        self.assertEqual(verification.values(self.report, self.pack)[0], "incomplete")


class SensitivityAssuranceTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / sensitivity_assurance.LABEL_FILE
        self.labels = json.loads(path.read_bytes())
        scenarios = self.labels["scenario_order"]
        self.observed = {"model": {"scenarios": scenarios, "pairs": 64, "monotone_controls": 12,
                                    "monotone_matched": 12, "ranking": ["withdrawal", "backstop", "reserve"],
                                    "smallest_shortfall": 0, "largest_shortfall": 60},
                         "checks": [{"factor": factor, "property": "I25-MULTIVARIATE-LIQUIDITY", "matched": True,
                                     "first": 0.5807560137457045, "total": 0.7903780068728522,
                                     "exact_first": "169/291", "exact_total": "230/291"}
                                    for factor in self.labels["ratios"]]}

    def test_sensitivity_rechecks_numeric_estimates_instead_of_trusting_matched_flag(self):
        checks = sensitivity_assurance.comparisons(self.observed, self.labels)
        self.assertTrue(checks["withdrawal-first-order"])
        self.assertFalse(checks["reserve-first-order"])
        self.observed["checks"][0]["first"] = True
        self.assertFalse(sensitivity_assurance.comparisons(self.observed, self.labels)["withdrawal-first-order"])

    def test_missing_factor_is_incomplete_and_label_mutation_is_rejected(self):
        self.observed["checks"].pop()
        with self.assertRaisesRegex(Blocked, "sensitivity_factor_mismatch"):
            sensitivity_assurance.comparisons(self.observed, self.labels)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / sensitivity_assurance.LABEL_FILE
            path.parent.mkdir(parents=True)
            path.write_bytes(b"{}")
            with self.assertRaisesRegex(Blocked, "sensitivity_label_digest_mismatch"):
                sensitivity_assurance.review(root, lambda job: self.fail("read unapproved label"))


if __name__ == "__main__":
    unittest.main()
