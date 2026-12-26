"""Verify admission boundaries and independent observations for Phase 17."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
from foundation import Blocked
import assessment
import hevm_launch
import hevm_worker
import model_scope
import native_cases
import reference_proof_worker
import research_review
import reserve_worker


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Phase17Tests(unittest.TestCase):
    def test_native_data_schema_rejects_unknown_versions_booleans_and_duplicates(self):
        path = ROOT / "assessments/p17-native/liability-journal/native-assessment.json"
        raw = path.read_bytes()
        manifest = native_cases.read(raw)
        self.assertEqual(len(native_cases.controls(manifest)), 6)
        for invalid in (
            raw.replace(b'"schema": 1', b'"schema": true'),
            raw.replace(b'"schema": 1', b'"schema": 2'),
            raw.replace(b'"schema": 1', b'"schema": 1, "schema": 1'),
            raw.replace(b'"wire_format": "three-account-u64"', b'"wire_format": "host-executable"'),
        ):
            with self.subTest(invalid=invalid[:96]), self.assertRaises(ValueError):
                native_cases.read(invalid)

    def test_native_reference_rejects_negative_intermediate_even_if_final_state_reconciles(self):
        opening = (2, 0, 0)
        self.assertEqual(native_cases.expected(opening, True, ((0, 1, 3), (1, 0, 3))),
                         ("rejected", opening))
        self.assertEqual(native_cases.expected(opening, False, ((0, 1, 1),)), ("cancelled", opening))
        self.assertEqual(native_cases.expected(opening, True, ((0, 1, 2),)), ("committed", (0, 2, 0)))

    def test_native_manifest_is_reverified_before_staging(self):
        relative = "assessments/integration-case"
        original = ROOT / "assessments/p17-native/reserve-rollover/native-assessment.json"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / relative / native_cases.MANIFEST
            target.parent.mkdir(parents=True)
            shutil.copyfile(original, target)
            _, details = model_scope.native_input(root, relative, digest(original))
            self.assertEqual(details["wire_format"], "three-account-u64")
            target.write_bytes(target.read_bytes() + b"\n")
            with self.assertRaises(Blocked):
                model_scope.native_input(root, relative, digest(original))

    def test_vyper_preview_binds_manifest_and_source_without_enrollment(self):
        source = "assessments/p17-vyper-preview-v2"
        name = "p17-readonly-test-preview"
        pin = digest(ROOT / source / "vyper-assessment.json")
        with redirect_stdout(StringIO()) as buffer:
            result = assessment.main(["models", name, "--module", "E", "--engine", "vyper-admitted",
                                      "--vyper-source", source, "--vyper-sha256", pin,
                                      "--authorize-local-analysis", "--preview"])
        record = json.loads(buffer.getvalue())
        self.assertIn(result, (0, None))
        self.assertIs(record["registered"], False)
        self.assertEqual(record["vyper_package"]["sha256"], pin)
        self.assertEqual(record["vyper_package"]["file_sha256"], digest(ROOT / source / record["vyper_package"]["file"]))
        self.assertFalse(assessment.project_path(ROOT, name).exists())

    def test_proof_verdicts_must_identify_exact_controls_with_booleans(self):
        expected = reference_proof_worker.EXPECTED
        self.assertTrue(all(row["matched"] for row in reference_proof_worker.checks(json.dumps(expected))))
        inconsistent = dict(expected, multiply=False)
        self.assertFalse(reference_proof_worker.checks(json.dumps(inconsistent))[0]["matched"])
        with self.assertRaises(ValueError):
            reference_proof_worker.checks(json.dumps(dict(expected, multiply=1)))

    def test_liquidity_reference_rejects_unfunded_witness_and_wrong_status(self):
        case = {"id": "ring-fenced", "liquid": [10, 0], "need": [0, 3], "factor_bp": [10000, 10000], "pool": 3}
        correct = {"id": "ring-fenced", "status": 0, "allocation": [0, 3], "allocated": 3}
        self.assertTrue(reserve_worker.assess(case, correct)["matched"])
        self.assertFalse(reserve_worker.assess(case, dict(correct, allocation=[3, 0]))["matched"])
        self.assertFalse(reserve_worker.assess(dict(case, pool=2), correct)["matched"])

    def test_phase17_keeps_old_archive_results_and_unresolved_incident_status(self):
        old = research_review.review(ROOT, phase16=True)
        latest = research_review.review(ROOT, phase17=True)
        self.assertEqual(old["lines_screened"], latest["lines_screened"])
        self.assertGreater(latest["distinct_defensive_claims"], old["distinct_defensive_claims"])
        quote = next(row for row in latest["claims"] if row["requirement"] == "quote-backed-credit-atomicity")
        self.assertEqual(quote["archive_claim_status"], "incident_attribution_unadjudicated")

    def test_incomplete_hevm_reports_do_not_count_as_equivalence(self):
        self.assertEqual(hevm_launch.solver_arguments(hevm_launch.REQUEST), ("/bin/z3", "-st", "-in"))
        self.assertIsNone(hevm_launch.solver_arguments((*hevm_launch.REQUEST, "extra")))
        self.assertIsNone(hevm_launch.solver_arguments(("-c", "anything else")))
        self.assertEqual(hevm_worker.verdict({"status": "timed_out"}), "incomplete")
        self.assertEqual(hevm_worker.verdict({"status": "completed", "exit_code": 0, "stdout": "partial"}), "incomplete")
        self.assertEqual(hevm_worker.verdict({"status": "completed", "exit_code": 0,
                                             "stdout": "Contracts behave equivalently\nNo discrepancies found"}),
                         "equivalent")

    def test_wide_engine_profiles_are_separated(self):
        with self.assertRaises(Blocked):
            model_scope.selection(["O", "I"], ["alloy", "scipy"])
        with self.assertRaises(Blocked):
            model_scope.selection(["P", "E"], ["native-admitted", "vyper-admitted"])
        self.assertEqual(model_scope.selection(["I"], ["stress", "scipy"])["engines"], ["stress", "scipy"])


if __name__ == "__main__":
    unittest.main()
