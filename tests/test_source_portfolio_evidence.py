"""Check real source traces, private label review and packet boundaries."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
import advanced_source_evaluation as portfolio
import advanced_evaluation_audit as audit


class SourcePortfolioEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public, _ = portfolio.public()
        cls.private = json.loads((portfolio.BASE / 'private-labels.json').read_bytes())
        cls.review = json.loads((ROOT / 'research/omni-resumed/responses/adv-heldout-source-key-review.txt').read_bytes())

    def test_independent_review_must_support_every_exact_label_and_repair(self):
        self.assertEqual(len(audit.labels_checked(self.public, self.private, self.review)), 6)
        for change in ('missing', 'duplicate', 'veto', 'nonboolean'):
            response = deepcopy(self.review)
            if change == 'missing':
                response['records'].pop()
            elif change == 'duplicate':
                response['records'][-1] = response['records'][0]
            elif change == 'veto':
                response['records'][1]['repair_supported'] = False
            else:
                response['records'][0]['label_supported'] = 1
            with self.subTest(change=change), self.assertRaises(Blocked):
                audit.labels_checked(self.public, self.private, response)

    def test_completed_receipt_does_not_override_a_rejected_review(self):
        response = deepcopy(self.review)
        response['decisions']['acceptance'] = 'reject'
        with self.assertRaises(Blocked):
            audit.labels_checked(self.public, self.private, response)

    def test_evaluator_packet_does_not_receive_label_or_repair_payloads(self):
        packet = json.loads((ROOT / 'research/omni-resumed/packets/adv-heldout-source-arm-e.json').read_bytes())
        self.assertFalse(audit.public_packet_checked(packet, self.public, self.private)['private_labels_in_packet'])
        for value in (self.private, {'payload': self.private['labels'][1]['repair']}):
            changed = deepcopy(packet)
            changed['evidence']['unexpected'] = value
            with self.assertRaisesRegex(Blocked, 'private_label_leak'):
                audit.public_packet_checked(changed, self.public, self.private)

    def test_actual_entitlement_defect_survives_aggregate_conservation(self):
        row = json.loads((portfolio.BASE / 'adv-he4v2-k83/result.json').read_bytes())
        report = json.loads((ROOT / row['evidence']['path']).read_bytes())
        result = portfolio.grade_states(report, 'k83')
        self.assertEqual(result['status'], 'mismatch')
        self.assertTrue(any(item['field'] == 'after' for item in result['differences']))
        repaired = audit.execution('k83', repair=True)
        self.assertEqual(repaired['complete_state_status'], 'verified')
        self.assertEqual(repaired['typed_assertions'], {'satisfied': 60})

    def test_missing_raw_event_never_becomes_a_complete_source_judgment(self):
        row = json.loads((portfolio.BASE / 'adv-he4v2-k17/result.json').read_bytes())
        report = json.loads((ROOT / row['evidence']['path']).read_bytes())
        tool, = [item for item in report['artifact']['observation']['tools'] if item['tool'] == 'forge-package']
        transcript = json.loads(tool['stdout'])
        suite, = transcript.values()
        from ethereum_hash import keccak
        topic = '0x' + keccak(b'State(uint256,bool,uint256[8])').hex()
        events = suite['test_results']['test_RecordObservations()']['logs']
        events.pop(next(index for index, event in enumerate(events) if event['topics'] == [topic]))
        tool['stdout'] = json.dumps(transcript)
        with self.assertRaises(Blocked):
            portfolio.grade_states(report, 'k17')


if __name__ == '__main__':
    unittest.main()
