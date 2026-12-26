"""Check independent arithmetic labels and positive scope evidence controls."""
import itertools
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "references"), str(ROOT / "tools")]
from settlement_accounting import settlement
from offline_evaluation_coverage import boundary_status


class SettlementTests(unittest.TestCase):
    def test_reference_matches_separately_calculated_labels(self):
        labels = json.loads((ROOT / "tests/labels/offline_settlement.json").read_bytes())
        for name, row in labels.items():
            with self.subTest(case=name):
                self.assertEqual(list(settlement(*row["inputs"])), row["expected"])

    def test_exhaustive_small_allocations_and_waterfalls(self):
        for pool, a, b, c in itertools.product(range(9), range(5), range(5), range(5)):
            weights = (a, b, c)
            if not any(weights):
                continue
            result = settlement(pool, weights, 91, 25, a, b, 5_000)
            self.assertEqual(sum(result[:4]), pool)
            self.assertIn(result[3], range(3))
            self.assertEqual(result[4], 92)
            self.assertEqual(result[6] + result[7], a)
            self.assertEqual(result[6] + result[8], result[5])
            self.assertEqual(result[7] * result[8], 0)
            for weight, share in zip(weights, result[:3], strict=True):
                self.assertLessEqual(share * sum(weights), pool * weight)
                self.assertGreater((share + 1) * sum(weights), pool * weight)

    def test_uint64_maximum_and_zero_total_weight(self):
        big = 2**64 - 1
        self.assertEqual(settlement(big, (big, big, big), big, 10_000, big, big, 10_000),
                         (big // 3, big // 3, big // 3, big % 3, 2 * big, big, big, 0, 0))
        with self.assertRaisesRegex(ValueError, "zero total weight"):
            settlement(1, (0, 0, 0), 0, 0, 0, 0, 0)
        with self.assertRaisesRegex(ValueError, "outside settlement domain"):
            settlement(1, (1, 0, 0), 1, 10_001, 0, 0, 0)

    def test_aggregate_boundary_requires_both_observations(self):
        for observed in ((0, 0), (1, 0), (0, 1)):
            with self.subTest(observed=observed):
                self.assertEqual(boundary_status(*observed), "insufficient_evidence")
        self.assertEqual(boundary_status(1, 1), "exercised")


if __name__ == "__main__":
    unittest.main()
