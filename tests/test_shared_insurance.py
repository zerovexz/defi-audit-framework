from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from shared_insurance_assurance import run, settle


class SharedInsuranceTests(unittest.TestCase):
    def test_exact_grid_and_independent_epochs(self):
        row = run()
        self.assertEqual((row["sequence_epochs"],row["independent_scalar_labels"],row["rational_grid_cases"]),
                         (4,28,1625))

    def test_fractional_ties_follow_declared_ids_not_insertion_order(self):
        loss = {"indigo":1,"cedar":1,"amber":1}
        result = settle(dict.fromkeys(loss,0),loss,0,2)
        self.assertEqual(result.payments,{"amber":1,"cedar":1,"indigo":0})
        self.assertEqual(result.debts,{"amber":0,"cedar":0,"indigo":1})

    def test_combined_state_width_stays_usable_at_next_epoch(self):
        limit = 2**64-1
        self.assertEqual(settle({"amber":limit},{"amber":0},0,0).debts,{"amber":limit})
        with self.assertRaisesRegex(ValueError,"combined balance"):
            settle({"amber":limit},{"amber":1},0,0)
        with self.assertRaisesRegex(ValueError,"combined balance"):
            settle({"amber":0},{"amber":0},limit,1)


if __name__ == "__main__":
    unittest.main()
