"""Guard independent comparison where two tools could agree on an incorrect outcome."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from foundation import Blocked
from phase26_evidence import compare


class LocalEngineGrades(unittest.TestCase):
    def test_equal_but_incorrect_evm_states_fail_both_grades(self):
        expected = {"accepted": {"accepted": True, "journal": 7}}
        bad = {"accepted": True, "journal": 8}
        tool = {"checks": [{"case": "accepted", "geth": bad, "forge": bad, "matched": True}]}
        self.assertEqual(compare("geth-evm", tool, expected),
                         {"geth-accepted": False, "forge-accepted": False})

    def test_repeated_formal_query_cannot_fill_independent_obligation_slots(self):
        query = {"query": "loop.smt2", "verdict": "unsat"}
        tool = {"checks": [{"case": "correct", "obligations": [query, query]},
                           {"case": "opposed", "obligations": [{"query": "control.smt2", "verdict": "sat"}]}]}
        with self.assertRaisesRegex(Blocked, "generated_obligation_count_changed"):
            compare("why3", tool, {"correct": 2, "opposed": 1})
