"""Interrupted proposals and citation substitutions must not become reviewed historical facts."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_history_supplement import BASE, ORIGINAL, citations, publish, recover
from foundation import Blocked


class HistoricalSupplement(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT / f'research/omni-resumed/responses/{ORIGINAL}.txt').read_text(encoding='utf-8')
        self.ledger = json.loads((ROOT / BASE / 'source-ledger.json').read_bytes())
        self.proposal = json.loads((ROOT / BASE / 'proposed-supplement.json').read_bytes())

    def test_recovers_nine_complete_objects_without_completing_truncated_json(self):
        with self.assertRaises(json.JSONDecodeError):
            json.loads(self.raw)
        decoded = recover(self.raw)
        self.assertEqual(len(decoded['records']), 9)
        self.assertEqual(len(decoded['ignored_incomplete_objects']), 1)
        for span, record in zip(decoded['decoded_spans'], decoded['records'], strict=True):
            segment = self.raw[span['character_start']:span['character_end']]
            self.assertEqual(json.loads(segment), record)
            self.assertEqual(self.raw.encode()[span['utf8_start']:span['utf8_end']], segment.encode())

    def test_conflicting_duplicate_candidate_is_rejected(self):
        row = recover(self.raw)['records'][0]
        changed = deepcopy(row)
        changed['mechanism'] = 'unsupported substituted explanation'
        with self.assertRaises(Blocked):
            recover(json.dumps(row) + '\n' + json.dumps(changed))

    def test_exact_sources_and_nine_quotes_validate(self):
        checked = citations(self.proposal['records'], self.ledger)
        self.assertEqual(len(checked), 9)
        self.assertTrue(all(row['exact_quote_verified'] for row in checked))
        self.assertEqual(len({row['incident_id'] for row in self.proposal['records']}), 8)

    def test_original_whitespace_discrepancy_is_not_silently_normalized(self):
        with self.assertRaisesRegex(Blocked, 'history_exact_quote_mismatch cryptsy'):
            citations(recover(self.raw)['records'], self.ledger)

    def test_missing_record_and_duplicate_cannot_hide_an_unreviewed_candidate(self):
        original = self.proposal['records']
        for rows in (original[:-1], [*original, original[0]]):
            with self.subTest(count=len(rows)), self.assertRaises(Blocked):
                citations(rows, self.ledger)

    def test_source_substitution_and_false_line_locator_are_rejected(self):
        records = deepcopy(self.proposal['records'])
        records[0]['evidence']['file'] = records[1]['evidence']['file']
        with self.assertRaises(Blocked):
            citations(records, self.ledger)
        records = deepcopy(self.proposal['records'])
        records[0]['evidence']['quote_line'] -= 2
        with self.assertRaises(Blocked):
            citations(records, self.ledger)

    def test_source_hash_change_and_out_of_range_support_are_rejected(self):
        ledger = deepcopy(self.ledger)
        ledger['candidates'][0]['fetch']['text']['sha256'] = '0' * 64
        with self.assertRaises(Blocked):
            citations(self.proposal['records'], ledger)
        records = deepcopy(self.proposal['records'])
        records[0]['evidence']['support_lines'] = '215-999999'
        with self.assertRaises(Blocked):
            citations(records, self.ledger)

    def test_accepted_advisory_text_from_incomplete_dispatch_cannot_publish_acceptance(self):
        with self.assertRaisesRegex(Blocked, 'completed_authorized_review_required'):
            publish()


if __name__ == '__main__':
    unittest.main()
