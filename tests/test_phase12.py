"""Regression checks for Phase 12 scope, parsing, and evidence classification."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import deep_models
import engine_results
from foundation import Blocked
import model_scope
from r1cs_reference import check, decode, matches_conservation


FIELD = 21888242871839275222246405745257275088548364400416034343698204186575808495617


def r1cs_fixture():
    header = struct.pack("<I", 32) + FIELD.to_bytes(32, "little") + struct.pack("<IIIIQI", 4, 0, 1, 2, 4, 1)

    def combination(terms):
        return struct.pack("<I", len(terms)) + b"".join(
            struct.pack("<I", wire) + coefficient.to_bytes(32, "little") for wire, coefficient in terms)

    equation = combination([(0, 1)]) + combination([(2, 1), (3, 1)]) + combination([(1, 1)])
    return (struct.pack("<4sII", b"r1cs", 1, 2) + struct.pack("<IQ", 1, len(header)) + header
            + struct.pack("<IQ", 2, len(equation)) + equation)


class Phase12Tests(unittest.TestCase):
    def test_module_selection_enforces_compatibility_and_saved_choices(self):
        self.assertEqual(model_scope.selection(["Q", "O"])["engines"], ["z3", "cvc5", "state-space", "circuit"])
        self.assertEqual(model_scope.selection(["O"], ["z3"])["engines"], ["z3"])
        with self.assertRaises(Blocked):
            model_scope.selection(["P"], ["circuit"])

    def test_capability_catalog_exposes_fixed_pilot_bounds(self):
        circuit = model_scope.describe(ROOT)["Q"]
        self.assertEqual(circuit["fixed_engine_pilots"][0]["property"], "Q12-R1CS-CONSERVE")
        self.assertIn("circuit", circuit["compatible_engines"])

    def test_finite_settlement_explores_only_reachable_states(self):
        result = deep_models.explore()
        self.assertEqual(result["status"], "completed")
        row, = result["checks"]
        self.assertEqual((row["states"], row["transitions"]), (13, 18))
        self.assertTrue(row["settled_reachable"])
        self.assertFalse(row["incorrect"])

    def test_r1cs_distinguishes_equation_and_public_binding(self):
        field, constraints = decode(r1cs_fixture())
        self.assertTrue(check(field, constraints, [1, 12, 7, 5], [12]))
        self.assertTrue(matches_conservation(field, constraints))
        scaled = [({0: 1}, {2: 2, 3: 2}, {1: 2})]
        self.assertTrue(matches_conservation(field, scaled))
        self.assertFalse(check(field, constraints, [1, 12, 7, 5], [13]))
        self.assertFalse(check(field, constraints, [1, 13, 7, 5], [13]))
        self.assertFalse(check(field, constraints, [1, 12, 7 + FIELD, 5], [12]))
        self.assertFalse(matches_conservation(field, constraints + constraints))
        self.assertFalse(matches_conservation(field + 1, constraints))
        self.assertFalse(matches_conservation(field, [({0: 1}, {2: 1, 3: 1}, {1: 1, 0: 1})]))

    def test_r1cs_rejects_truncated_file(self):
        with self.assertRaises(ValueError):
            decode(r1cs_fixture()[:-1])

    def test_r1cs_polynomial_rejects_a_correction_invisible_to_witness_controls(self):
        # Adding left*(left-7) leaves the reviewed valid examples at left=0 or 7 unchanged.
        changed = [({2: 1}, {2: 1, 0: FIELD - 7}, {1: 1, 2: FIELD - 1, 3: FIELD - 1})]
        self.assertTrue(check(FIELD, changed, [1, 12, 7, 5], [12]))
        self.assertTrue(check(FIELD, changed, [1, 0, 0, 0], [0]))
        self.assertFalse(matches_conservation(FIELD, changed))

    def test_r1cs_witness_allows_field_wrap_without_range_constraints(self):
        field, constraints = decode(r1cs_fixture())
        self.assertTrue(check(field, constraints, [1, 0, field - 1, 1], [0]))
        self.assertFalse(check(field, constraints, [1, 0, field, 0], [0]))

    def test_solver_distinguishes_diagnostic_from_partial_failure(self):
        result = {"status": "completed", "exit_code": 1, "stdout":
                  'unsat\n(error "line 20 column 7: model is not available")\n'}
        self.assertEqual(deep_models.solver_output(result), ("unsat", "diagnostic_query_has_no_model"))
        for invalid in [{"stdout": "unsat\n"}, {"stderr": "unrelated error"}, {"status": "timed_out"}]:
            self.assertEqual(deep_models.solver_output(dict(result, **invalid)), ("incomplete", None))

    def test_normalization_retains_shared_solver_lineage(self):
        rows = engine_results.normalized({"tools": [
            {"tool": "smtchecker-z3", "status": "completed"},
            {"tool": "finite-state", "status": "completed"},
            {"tool": "circom-r1cs", "status": "unavailable"},
        ]}, "digest")
        self.assertEqual([row["engine"] for row in rows], ["smtchecker", "finite-state", "circom"])
        self.assertEqual(rows[0]["shared_components"], ["solc", "z3"])
        self.assertEqual(rows[-1]["status"], "unavailable")
