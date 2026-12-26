"""Verify independent measurements, applicability and grading boundaries."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from foundation import Blocked
import verification
import verification_suite


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.pin = "a" * 64
        self.job = "c" * 32
        self.portfolio = {"schema": 1, "description": "Pinned local test",
                          "packages": {"vault": {"project": "demo", "manifest_sha256": self.pin,
                                                  "measurements": {
                                                      "cash": {"property": "TEST-CASH", "unit": "asset", "origin": "independent_reference"},
                                                      "shares": {"property": "TEST-SHARES", "unit": "share", "origin": "independent_reference"},
                                                      "gate": {"property": "TEST-GATE", "unit": "status", "origin": "independent_reference"}}}},
                          "checks": [{"id": "cash-remains", "package": "vault", "requirement": "vault-share-pricing",
                                      "purpose": "assessment", "assumptions": "One bounded local balance.",
                                      "limit": "Fixed ordinary asset.", "when": None,
                                      "assert": {"relation": "equal", "left": {"fact": "cash"},
                                                 "right": {"value": 20, "unit": "asset"}}}]}
        trace = [[1, 20, 200, 0, 0], [2, 20, 0, 0, 0], [3, 0, 0, 0, 0]]
        self.report = {"status": "completed", "artifact_verified": True, "evidence_hash": "b" * 64,
                       "scope": {"type": "admitted_package", "project": "demo", "network": False,
                                 "manifest_sha256": self.pin, "specification": {
                                     "checks": [{"property": ref["property"], "origin": ref["origin"]}
                                                for ref in self.portfolio["packages"]["vault"]["measurements"].values()]}},
                       "artifact": {"observation": {"manifest_sha256": self.pin,
                                                    "tools": [{"tool": "forge-package", "status": "completed",
                                                               "observations": trace}]}}}

    def run_portfolio(self):
        plan = verification.validate(self.portfolio, {"vault-share-pricing"})
        return verification.evaluate(plan, {"vault": self.job}, lambda _: self.report)

    def test_reads_observation_instead_of_recorder_expected_value(self):
        state = self.run_portfolio()["checks"][0]
        self.assertEqual((state["left"], state["right"], state["status"]), (20, 20, "satisfied"))
        row = self.report["artifact"]["observation"]["tools"][0]["observations"][0]
        row[1] = 21
        self.assertEqual(self.run_portfolio()["checks"][0]["status"], "violated")

    def test_bad_units_and_vacuous_specifications_are_rejected(self):
        predicate = self.portfolio["checks"][0]["assert"]
        predicate["right"] = {"fact": "shares"}
        with self.assertRaisesRegex(Blocked, "mixed_units"):
            self.run_portfolio()
        predicate["right"] = predicate["left"].copy()
        with self.assertRaisesRegex(Blocked, "invalid_comparison"):
            self.run_portfolio()

    def test_unavailable_evidence_and_unmet_precondition_remain_distinct(self):
        self.portfolio["checks"][0]["when"] = {"relation": "equal", "left": {"fact": "gate"},
                                              "right": {"unit": "status", "value": 1}}
        self.assertEqual(self.run_portfolio()["checks"][0]["status"], "not_applicable")
        self.report["artifact_verified"] = False
        self.assertEqual(self.run_portfolio()["checks"][0]["status"], "incomplete")
        self.report["scope"]["manifest_sha256"] = "d" * 64
        self.assertEqual(self.run_portfolio()["checks"][0]["status"], "unsupported")

    def test_recorder_controls_are_classified_explicitly(self):
        self.portfolio["packages"]["vault"]["measurements"]["cash"]["origin"] = "calibration_control"
        self.report["scope"]["specification"]["checks"][0]["origin"] = "calibration_control"
        with self.assertRaisesRegex(Blocked, "recorded_controls_require_explicit_scope"):
            self.run_portfolio()
        self.portfolio["checks"][0]["purpose"] = "recorder_control"
        self.portfolio["checks"][0]["assert"]["right"]["value"] = 19
        graded = verification_suite.score(self.run_portfolio(), {"cash-remains": "violated"})
        self.assertEqual(graded["metrics"]["recorder_controls_detected"], 1)
        self.assertEqual(graded["verified_assessment_checks"], {})

    def test_human_record_is_bound_without_overwriting_evidence(self):
        result = dict(self.run_portfolio(), plan_sha256="e" * 64)
        decision = {"schema": 1, "plan_sha256": result["plan_sha256"],
                    "assessment_sha256": verification.assessment_digest(result),
                    "decisions": {"cash-remains": {"disposition": "acknowledged", "reason": "Matches the reviewed amount."}}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            relative = "research/adjudications/demo.json"
            doc = root / relative
            doc.parent.mkdir(parents=True)
            data = json.dumps(decision).encode()
            doc.write_bytes(data)
            pin = hashlib.sha256(data).hexdigest()
            before = deepcopy(result)
            got = verification.adjudicate(root, relative, pin, result)
            self.assertEqual(got["status"], "recorded")
            self.assertEqual(result, before)
            result["checks"][0]["status"] = "violated"
            with self.assertRaisesRegex(Blocked, "adjudication_evidence_binding_mismatch"):
                verification.adjudicate(root, relative, pin, result)

    def test_missing_and_false_results_have_different_metrics(self):
        report = self.run_portfolio()
        false_result = deepcopy(report)
        false_result["checks"][0]["status"] = "violated"
        self.assertEqual(verification_suite.score(false_result, {"cash-remains": "satisfied"})["metrics"]["false_positives"], 1)
        missing = deepcopy(report)
        missing["checks"][0]["status"] = "incomplete"
        metrics = verification_suite.score(missing, {"cash-remains": "violated"})["metrics"]
        self.assertEqual((metrics["incomplete_executions"], metrics["missed_expected_violations"]), (1, 0))


if __name__ == "__main__":
    unittest.main()
