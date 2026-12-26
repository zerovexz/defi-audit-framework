"""Finite model controls must retain crash witnesses and stay separate from source proof."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import settlement_commit_model as model


class CommitModelControls(unittest.TestCase):
    def test_atomic_commit_exhausts_declared_finite_domain(self):
        result = model.check('atomic')
        self.assertEqual(result['status'], 'verified_model')
        self.assertEqual(result['counterexamples'], [])
        self.assertTrue(result['exhaustive'])
        self.assertFalse(result['source_equivalence'])

    def test_identity_first_exposes_journal_without_payment(self):
        result = model.check('identity-first')
        self.assertEqual(result['status'], 'counterexample')
        self.assertTrue(any(row['state'][0] == 0 and row['state'][1] for row in result['counterexamples']))

    def test_effects_first_crash_retry_can_duplicate_payment(self):
        result = model.check('effects-first')
        witness = next(row for row in result['counterexamples'] if row['state'][0] > 1)
        self.assertIn('crash-restart', witness['witness'])
        self.assertGreater(witness['witness'].count('commit-effects'), 1)


if __name__ == '__main__':
    unittest.main()
