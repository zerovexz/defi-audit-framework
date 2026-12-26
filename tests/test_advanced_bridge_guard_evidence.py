"""Direct-call roles, valid-state controls and exact rejection reasons must survive recorder tampering."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_bridge_guard_evidence import PROBE, STATE, inspect
from foundation import Blocked


class DirectBookEvidence(unittest.TestCase):
    def setUp(self):
        self.base = ROOT / 'research/advanced-program/bridge/direct-books'
        self.frozen = json.loads((self.base / 'freeze.json').read_bytes())
        self.tool = self.tool_for('clean')
        self.document = json.loads(self.tool['stdout'])
        suite, = self.document.values()
        self.events = suite['test_results']['test_RecordObservations()']['logs']

    def tool_for(self, variant):
        grade = json.loads((self.base / f'adv-bridge-guards-{variant}/full-state-grade.json').read_bytes())
        report = json.loads((ROOT / f'runs/exports/{grade["job"]}.json').read_bytes())
        return deepcopy(next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package'))

    def grade(self):
        self.tool['stdout'] = json.dumps(self.document)
        return inspect(self.tool, self.frozen)

    def replace_word(self, event, index, value):
        data = bytearray.fromhex(event['data'][2:])
        data[index*32:(index+1)*32] = value.to_bytes(32, 'big')
        event['data'] = '0x' + data.hex()

    def test_all_eleven_methods_reject_both_callers_without_state_change(self):
        result = self.grade()
        self.assertEqual(result['status'], 'verified')
        self.assertEqual(result['committed_direct_calls'], 0)
        self.assertEqual(result['state_snapshots'], 44)

    def test_guard_removal_controls_execute_each_otherwise_valid_direct_call(self):
        for control in self.frozen['controls']:
            result = inspect(self.tool_for(control['variant']), self.frozen)
            self.assertEqual(result['committed_direct_calls'], control['expected_committed'])
            for row in result['results']:
                self.assertEqual(row['status'] == 'mismatch', row['book'] == control['mismatching_book'])

    def test_missing_duplicate_or_reordered_events_are_rejected(self):
        original = deepcopy(self.events)
        for changed in (original[:-2], [original[0], *original], [original[1], original[0], *original[2:]]):
            self.events[:] = changed
            with self.assertRaises(Blocked):
                self.grade()

    def test_other_rejection_reason_does_not_count_as_guard_evidence(self):
        event = next(row for row in self.events if row['topics'] == [PROBE])
        data = bytearray.fromhex(event['data'][2:])
        returned = int.from_bytes(data[10*32:11*32], 'big')
        data[returned+32+68] ^= 1
        event['data'] = '0x' + data.hex()
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')
        self.assertTrue(any(row['field'] == 'returned' for row in result['differences']))

    def test_bridge_owner_is_not_accepted_as_the_book_coordinator(self):
        event = next(row for row in self.events if row['topics'] == [PROBE])
        data = bytes.fromhex(event['data'][2:])
        self.replace_word(event, 6, int.from_bytes(data[7*32:8*32], 'big'))
        result = self.grade()
        self.assertTrue(any(row['field'] == 'coordinator' for row in result['differences']))

    def test_reused_bridge_cannot_satisfy_independent_probe_deployments(self):
        first, second, *_ = [row for row in self.events if row['topics'] == [PROBE]]
        data = bytes.fromhex(first['data'][2:])
        bridge = int.from_bytes(data[3*32:4*32], 'big')
        self.replace_word(second, 3, bridge)
        with self.assertRaises(Blocked):
            self.grade()

    def test_unchanged_conserved_but_wrong_starting_state_is_detected(self):
        pair = [row for row in self.events if row['topics'] == [STATE]][:2]
        for event in pair:
            self.replace_word(event, 4+6, 99)
            self.replace_word(event, 4+7, 101)
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')
        self.assertTrue(result['results'][0]['state_unchanged'])

    def test_changed_calldata_is_not_replaced_with_frozen_input(self):
        event = next(row for row in self.events if row['topics'] == [PROBE])
        data = bytearray.fromhex(event['data'][2:])
        offset = int.from_bytes(data[8*32:9*32], 'big')
        data[offset+32] ^= 1
        event['data'] = '0x' + data.hex()
        result = self.grade()
        self.assertTrue(any(row['field'] == 'input' for row in result['differences']))


if __name__ == '__main__':
    unittest.main()
