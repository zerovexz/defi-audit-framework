"""Missing, reordered and semantically wrong observations must not acquire bridge assurance."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_bridge_assurance import calldata
from advanced_bridge_evidence import ACTION, STATE, inspect
from foundation import Blocked


def word(number):
    return number.to_bytes(32, 'big')


def dynamic(value):
    return word(len(value)) + value + bytes((-len(value)) % 32)


class BridgeObservations(unittest.TestCase):
    def setUp(self):
        frozen = json.loads((ROOT / 'research/advanced-program/bridge/freeze.json').read_bytes())
        self.scenario = deepcopy(frozen['scenarios'][0])
        self.scenario['actions'] = self.scenario['actions'][:5]
        self.inputs = [calldata(row['input']).hex() for row in self.scenario['actions']]
        self.events = []
        emitter = '0x' + 'a' * 40
        for step, row in enumerate(self.scenario['actions'], 1):
            before = b''.join(word(value) for value in row['before'])
            after = b''.join(word(value) for value in row['after'])
            data = bytes.fromhex(self.inputs[step - 1])
            returned = b'' if row['accepted'] else b'educational-rejection'
            actor = int('a' * 40 if row['input']['authorized'] else 'b' * 40, 16)
            action = (word(step) + word(actor) + word(160) + word(int(row['accepted']))
                      + word(160 + len(dynamic(data))) + dynamic(data) + dynamic(returned))
            for topic, raw in ((STATE, word(step) + word(0) + word(96) + word(29) + before),
                               (ACTION, action),
                               (STATE, word(step) + word(1) + word(96) + word(29) + after)):
                self.events.append({'address': emitter, 'topics': [topic], 'data': '0x' + raw.hex()})

    def grade(self):
        transcript = {'Record.sol:Recorder': {'test_results': {'test_RecordObservations()': {
            'status': 'Success', 'logs': self.events}}}}
        tool = {'status': 'completed', 'exit_code': 0, 'stdout': json.dumps(transcript)}
        return inspect(tool, self.scenario, self.inputs)

    def test_complete_input_bound_snapshots_match_frozen_reference(self):
        result = self.grade()
        self.assertEqual(result['status'], 'verified')
        self.assertEqual(result['state_snapshots'], 10)

    def test_missing_duplicate_and_reordered_events_are_blocked(self):
        original = deepcopy(self.events)
        for changed in (original[:-1], original + [original[-1]], [original[1], original[0], *original[2:]]):
            self.events = changed
            with self.assertRaises(Blocked):
                self.grade()

    def test_emitter_substitution_is_not_accepted_as_same_recorder(self):
        self.events[1]['address'] = '0x' + 'c' * 40
        with self.assertRaises(Blocked):
            self.grade()

    def test_snapshot_truncation_is_blocked(self):
        self.events[0]['data'] = self.events[0]['data'][:-64]
        with self.assertRaises(Blocked):
            self.grade()

    def test_expected_actions_do_not_replace_recorded_calldata(self):
        event = self.events[1]
        data = bytearray.fromhex(event['data'][2:])
        data[192] ^= 1
        event['data'] = '0x' + data.hex()
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')
        self.assertTrue(any(row['field'] == 'input' for row in result['differences']))

    def test_conservation_does_not_establish_receipt_entitlement(self):
        event = self.events[-1]
        data = bytearray.fromhex(event['data'][2:])
        offset = (4 + 13) * 32
        data[offset:offset + 32] = word(1)
        event['data'] = '0x' + data.hex()
        result = self.grade()
        self.assertEqual(result['status'], 'mismatch')
        self.assertEqual(result['sequence_properties']['status'], 'satisfied')


if __name__ == '__main__':
    unittest.main()
