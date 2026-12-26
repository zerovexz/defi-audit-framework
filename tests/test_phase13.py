"""Regression controls for reusable plans and bounded Phase 13 evidence."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import assessment_plan
from foundation import Blocked
import ingestion
import model_scope
import native_parity
import nested_layout
import proof_worker
import relations
import spec_library
import tlc_worker


class Phase13Tests(unittest.TestCase):
    def test_requirements_have_unique_ids_and_explicit_category_binding(self):
        catalog = spec_library.catalog(ROOT)["requirements"]
        self.assertEqual(len({item["id"] for item in catalog}), 11)
        path = ROOT / "assessments/p13-recovery/specification.json"
        spec = relations.validate(json.loads(path.read_bytes()))
        binding = spec_library.binding(ROOT, "withdrawal-lifecycle", spec)
        self.assertEqual(binding["applications"]["R13-GRACE-CREDIT"], "uptime-recovery")
        with self.assertRaises(Blocked):
            spec_library.binding(ROOT, "stableswap-accounting", spec)

    def test_compile_only_plan_never_requires_forge(self):
        scope = {"capabilities": ["compile", "architecture"]}
        row = {"status": "available", "missing_dependencies": [], "limitation": "scope", "shared_components": []}
        with patch.object(assessment_plan.engine_results, "describe", return_value={"solc": row, "pashov": row}):
            self.assertEqual([x["engine"] for x in assessment_plan.engine_steps(ROOT, scope)], ["solc", "pashov"])

    def test_pending_and_failed_work_never_appears_verified(self):
        spec = {"property": "R13-CONTROL", "origin": "calibration_control", "requirement": "authorization-handoff"}
        scope = {"specification": {"checks": [spec]}}
        self.assertEqual(assessment_plan.property_results(scope, {}, "pending")[0]["status"], "planned")
        self.assertEqual(assessment_plan.property_results(scope, {}, "failed")[0]["status"], "incomplete")
        observation = dict(spec, row=1, verdict="mismatch", expected=10, observed=11)
        measured = assessment_plan.property_results(scope, {"observations": [observation]}, "completed")
        self.assertEqual(measured[0]["status"], "calibration_detected")

    def test_independent_invariant_accepts_rounding_only_within_bound(self):
        spec = {"checks": [{"operator": "stable_d"}]}
        self.assertEqual(relations.stable_d(200, 200, 25), (400, True))
        self.assertEqual(relations.stable_d(800, 200, 25), (994, False))
        self.assertEqual(relations.stable_d(200, 800, 25), (994, False))
        self.assertEqual(relations.compare([[1, 995, 800, 200, 25]], spec)[0]["verdict"], "match")
        self.assertEqual(relations.compare([[1, 996, 800, 200, 25]], spec)[0]["verdict"], "mismatch")
        with self.assertRaises(Blocked):
            relations.compare([[1, 0, 0, 200, 25]], spec)

    def test_native_manifests_are_passive_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "fixtures" / "native"
            path.mkdir(parents=True)
            (path / "main.go").write_text("package main", encoding="utf-8")
            (path / "go.mod").write_text("module local/module\nrequire github.com/org/example v1.2.3\n",
                                         encoding="utf-8")
            data = ingestion.inventory(root, "fixtures/native")
            self.assertEqual(data["languages"], ["Go"])
            self.assertEqual(data["build_systems"], ["Go modules"])
            self.assertEqual(data["dependencies"]["go_modules"], [["github.com/org/example", "v1.2.3"]])
            self.assertIn("run_tests", data["capabilities"]["unsupported"])

    def test_new_engines_are_explicit_and_compatible(self):
        self.assertNotIn("tlc", model_scope.selection(["O"])["engines"])
        self.assertEqual(model_scope.selection(["Q", "O"], ["tlc", "gnark"])["engines"], ["tlc", "gnark"])
        with self.assertRaises(Blocked):
            model_scope.selection(["P"], ["gnark"])

    def test_temporal_output_requires_completion_and_named_control(self):
        prefix = "17 states generated, 11 distinct states found, 0 states left on queue."
        row = dict(status="completed", exit_code=0, stdout=prefix)
        self.assertEqual(tlc_worker.outcome("Verified", row)[0], "incomplete")
        row["stdout"] += " Finished checking temporal properties. Model checking completed. No error has been found."
        self.assertEqual(tlc_worker.outcome("Verified", row)[0], "verified")
        wrong = dict(row, exit_code=12, stdout=prefix + " Error: Invariant IncorrectNoDelivery is violated.")
        self.assertEqual(tlc_worker.outcome("Incorrect", wrong)[0], "incorrect_invariant_rejected")
        self.assertEqual(tlc_worker.outcome("Incorrect", dict(wrong, exit_code=1))[0], "incomplete")

    def test_proof_output_keeps_distinct_controls(self):
        row = {key: True for key in proof_worker.CONTROLS}
        row.update(constraints=19, proof_sha256="b" * 64)
        self.assertEqual(proof_worker.decode_result(json.dumps(row)), row)
        row["correct_public_verified"] = 1
        with self.assertRaises(ValueError):
            proof_worker.decode_result(json.dumps(row))

    def test_native_reference_conserves_even_above_single_uint64_total(self):
        for (debit, credit, _, _, _), reference in zip(native_parity.INPUTS, native_parity.expected_states()):
            self.assertEqual(debit + credit, sum(reference))
            self.assertLessEqual(max(reference), native_parity.MAX)

    def test_nested_layout_checks_field_locations_and_type_widths(self):
        def artifact(width):
            return {"storage": [{"label": "positions", "slot": "0", "offset": 0, "type": "mapping"}],
                    "types": {
                        "mapping": {"encoding": "mapping", "numberOfBytes": "32", "value": "position"},
                        "position": {"encoding": "inplace", "numberOfBytes": "32",
                                     "members": [{"label": "principal", "slot": "0", "offset": 0, "type": "amount"}]},
                        "amount": {"encoding": "inplace", "numberOfBytes": str(width), "label": "uint"},
                    }}
        self.assertIsNone(nested_layout.compare(artifact(16), artifact(16)))
        self.assertEqual(nested_layout.compare(artifact(16), artifact(8)),
                         "storage.positions.value.principal:type_width_or_encoding")
