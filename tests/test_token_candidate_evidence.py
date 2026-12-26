"""Tamper with captured explicit-token observations while keeping frozen policy unchanged."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
import token_base_evidence as evidence


class TokenCandidateEvidence(unittest.TestCase):
    def setUp(self):
        base = ROOT / 'research/advanced-program/solana/token-base-v4'
        marker = json.loads((base / 'latest.json').read_bytes())
        raw = json.loads((ROOT / marker['stdout']['path']).read_bytes())
        self.rows = [json.loads(line) for line in raw['stdout'].splitlines()]
        self.expected = json.loads((base / 'freeze.json').read_bytes())['expected']

    def grade(self):
        return evidence.grade(''.join(json.dumps(row) + '\n' for row in self.rows), self.expected)

    def test_original_sixteen_transactions_match_without_compatibility_promotion(self):
        result = self.grade()
        self.assertEqual((result['transactions'], result['accepted'], result['rejected']), (16, 8, 8))
        self.assertEqual(result['status'], 'matched_candidate')
        self.assertFalse(result['token_compatibility_qualified'])
        self.assertFalse(result['source_equivalence'])

    def test_missing_transaction_is_incomplete(self):
        self.rows.pop()
        with self.assertRaises(Blocked):
            self.grade()

    def test_nonpayer_mutation_and_wrong_fee_on_rejection_are_detected(self):
        row = next(row for row in self.rows if row['id'] == 'second-instruction-rollback')
        row['after'][-1]['data'] = row['after'][-1]['data'][:-2] + '01'
        row['result']['fee'] = 0
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')
        self.assertTrue(any(item['field'] == 'after' for item in result['differences']))
        self.assertTrue(any(item['field'] == 'result.fee' for item in result['differences']))

    def test_first_success_and_compute_measurements_cannot_be_omitted(self):
        row = next(row for row in self.rows if row['id'] == 'second-instruction-rollback')
        row['result']['logs'] = [line for line in row['result']['logs'] if not line.endswith(' success')]
        row['simulation']['compute_units'] = True
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')
        self.assertTrue(any(item['field'] == 'first_instruction_succeeded' for item in result['differences']))

    def test_simulation_persistence_or_lost_close_rent_is_detected(self):
        first = self.rows[0]
        first['after_simulation'] = deepcopy(first['after'])
        closed = next(row for row in self.rows if row['id'] == 'close-destination')
        recipient = next(account for account in closed['after'] if account['address'] == evidence.OTHER)
        recipient['lamports'] -= evidence.LAMPORTS
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')
        self.assertTrue(any(item['field'] == 'after_simulation' for item in result['differences']))


if __name__ == '__main__':
    unittest.main()
