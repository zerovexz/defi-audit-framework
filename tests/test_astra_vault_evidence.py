"""Check that the vault grader keeps its reviewed arithmetic independent of the recorder."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from astra_vault_evidence import compare, labels, reference_traces
from foundation import Blocked


ROOT = Path(__file__).resolve().parents[1]


class StrategyGraderTest(unittest.TestCase):
    def setUp(self):
        self.rubric = labels(ROOT)

    def test_scope_and_lock_refusals_preserve_balances(self):
        states = reference_traces(self.rubric)
        previous = states["liquid-payment"]
        for reason in ("locked-term-refusal", "liquid-scope-refusal"):
            self.assertEqual(states[reason], dict(previous, accepted=0))
        self.assertEqual(
            states["priority-unwind"],
            dict(accepted=1, liquid=0, term=50, first_wallet=20, second_wallet=30,
                 first_shares=40, second_shares=10, supply=50),
        )
        self.assertEqual(states["last-exit"]["supply"], 0)

    def test_claimed_recorder_reference_cannot_conceal_wrong_observation(self):
        expected = reference_traces(self.rubric)
        actual = [[index, value, value, 0, 0]
                  for index, value in enumerate((v for state in expected.values() for v in state.values()), 1)]
        actual[1][1:3] = [31, 31]
        checks = compare(actual, expected)
        self.assertEqual([(row["case"], row["field"]) for row in checks if not row["match"]], [("open", "liquid")])
        with self.assertRaisesRegex(Blocked, "withdrawal_measurement_count_changed"):
            compare(actual[:-1], expected)


if __name__ == "__main__":
    unittest.main()
