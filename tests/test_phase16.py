"""Regression tests for Phase 16 admission, reporting, and verdict parsing."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
from foundation import Blocked
import alloy_worker
import model_scope
import research_review
import spec_library
import vyper_worker
import workstreams


class Phase16Tests(unittest.TestCase):
    def test_alloy_controls_require_actual_solver_results(self):
        commands = {}
        for name in alloy_worker.EXPECTED:
            row = {"name": name, "type": "run", "scopes": ["exactly 2 Receipt"]}
            if name != "inconsistent":
                row["solution"] = [{"instances": [{"atoms": ["receipt0"]}]}]
            commands[name] = row
        receipt = {"solver": "SAT4J", "commands": commands}
        self.assertTrue(all(row["matched"] for row in alloy_worker.verdicts(receipt)))
        commands["inconsistent"]["solution"] = [{"instances": [{"atoms": ["receipt1"]}]}]
        self.assertFalse(all(row["matched"] for row in alloy_worker.verdicts(receipt)))
        commands["accepted"]["solution"] = []
        with self.assertRaises(ValueError):
            alloy_worker.verdicts(receipt)

    def test_vyper_requires_approved_abi_and_real_hex(self):
        abi = json.dumps(vyper_worker.ABI)
        self.assertEqual(vyper_worker.compile_output({"stdout": f"{abi}\n0x6000\n"}), "6000")
        for value in (f"{abi}\n0x60x0", f"{abi}\n0x6", "[]\n0x6000"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                vyper_worker.compile_output({"stdout": value})

    def test_scope_keeps_previous_model_shape_and_rejects_bad_pin(self):
        prior = model_scope.scope(ROOT, "old-model", ["O"], ["tlc"])
        self.assertNotIn("verification_input_sha256", prior)
        scope = model_scope.scope(ROOT, "new-model", ["O"], ["alloy"])
        model, digest = next(iter(scope["verification_input_sha256"].items()))
        self.assertEqual(digest, hashlib.sha256((ROOT / model).read_bytes()).hexdigest())
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / model
            altered.parent.mkdir(parents=True)
            altered.write_text("changed", encoding="utf-8")
            with self.assertRaises(Blocked):
                model_scope.verification_inputs(Path(directory), ["alloy"])

    def test_large_optional_runtimes_stay_separate(self):
        for engines in (["alloy", "vyper"], ["tlc", "vyper"], ["scribble", "vyper"]):
            with self.subTest(engines=engines), self.assertRaises(Blocked):
                model_scope.selection(["O", "E"], engines)
        self.assertEqual(model_scope.selection(["O"], ["alloy", "tlc"])["engines"], ["tlc", "alloy"])

    def test_archive_extension_preserves_phase15_and_reconciles_all_eligible_lines(self):
        past = research_review.review(ROOT, phase15=True)
        self.assertEqual(past["lines_screened"], 11098)
        report = research_review.review(ROOT, phase16=True)
        self.assertEqual(report["lines_screened"], report["eligible_lines_in_examined_sources"])
        self.assertEqual(report["lines_screened"], 38961)
        self.assertEqual(report["incident_claims_confirmed"], 0)

    def test_workstreams_include_every_current_requirement(self):
        revision = spec_library.latest(ROOT)
        base = spec_library.current(ROOT)
        expected = {row["id"] for row in revision["requirements"]}
        self.assertTrue({row["id"] for row in base["requirements"]} < expected)
        items = {"requirements": {row["id"]: {"support": row["support"], "basis": "catalog_scope_history"}
                                  for row in revision["requirements"]}}
        snapshot = workstreams.report(ROOT, items)
        reported = {row["id"] for workstream in snapshot["streams"].values() for row in workstream["requirements"]}
        self.assertEqual(reported, expected)
        self.assertEqual(len(snapshot["streams"]), 15)

if __name__ == "__main__":
    unittest.main()
