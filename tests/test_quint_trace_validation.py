"""Independently authored witness and recorder controls for the bounded settlement model."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import advanced_quint_worker as worker
from quint_trace_validation import MAX_TRACE_BYTES, TraceValidationError, validate_opposed_trace


def state(available, pending, settled, index):
    integer = lambda number: {'#bigint': str(number)}
    return {'#meta': {'index': index}, 'available': integer(available),
            'pending': {'#set': [integer(number) for number in pending]},
            'settled': {'#set': [integer(number) for number in settled]}}


def witness(reverse=False):
    middle = state(1, [0], [1], 1) if reverse else state(2, [1], [0], 1)
    return {'#meta': {'format': 'ITF'}, 'vars': ['available', 'pending', 'settled'],
            'states': [state(3, [0, 1], [], 0), middle, state(0, [], [0, 1], 2)]}


def raw(value):
    return json.dumps(value, separators=(',', ':')).encode()


class WitnessValidation(unittest.TestCase):
    def reject(self, change, code):
        data = witness()
        change(data)
        with self.assertRaisesRegex(TraceValidationError, code):
            validate_opposed_trace(raw(data))

    def test_both_payment_orders_and_retained_identity(self):
        for reverse in (False, True):
            data = raw(witness(reverse))
            checked = validate_opposed_trace(data)
            self.assertEqual(checked['trace_sha256'], sha256(data).hexdigest())
            self.assertEqual([row['claim'] for row in checked['transitions']], [1, 0] if reverse else [0, 1])
            self.assertEqual(checked['first_opposed_violation_index'], 2)

    def test_legal_idle_after_first_payment(self):
        data = witness()
        data['states'][1:1] = [deepcopy(data['states'][1]), deepcopy(data['states'][1])]
        for index, row in enumerate(data['states']):
            row['#meta']['index'] = index
        checked = validate_opposed_trace(raw(data))
        self.assertEqual([row['action'] for row in checked['transitions']], ['pay', 'idle', 'idle', 'pay'])

    def test_variables_and_state_fields_are_exact(self):
        for change in (lambda d: d['vars'].append('authority'),
                       lambda d: d['vars'].__setitem__(1, 'available'),
                       lambda d: d['states'][1].pop('pending'),
                       lambda d: d['states'][1].__setitem__('extra', {'#bigint': '1'})):
            with self.subTest(change=change):
                self.reject(change, 'variables')

    def test_domains_tags_and_set_duplicates(self):
        for field, value in (('available', {'#bigint': '01'}), ('available', {'#bigint': '4'}),
                             ('available', 2), ('available', {'#bigint': 2}),
                             ('pending', {'#set': [{'#bigint': '1'}, {'#bigint': '1'}]}),
                             ('settled', {'#set': [{'#bigint': '2'}]})):
            with self.subTest(field=field, value=value):
                self.reject(lambda d: d['states'][1].__setitem__(field, value),
                            'integer|duplicate_set_member')

    def test_lifecycle_and_conservation(self):
        self.reject(lambda d: d['states'][1].__setitem__('available', {'#bigint': '1'}), 'cash_conservation')
        self.reject(lambda d: d['states'][1].__setitem__('pending', {'#set': []}), 'lifecycle_partition')

    def test_valid_states_do_not_imply_legal_transitions(self):
        self.reject(lambda d: d['states'].insert(1, state(0, [], [0, 1], 1)), 'noncontiguous|impossible_transition')
        data = witness()
        data['states'] = [state(3, [0, 1], [], 0), state(3, [0, 1], [], 1), state(0, [], [0, 1], 2)]
        with self.assertRaisesRegex(TraceValidationError, 'idle_guard_false'):
            validate_opposed_trace(raw(data))
        data['states'] = [state(3, [0, 1], [], 0), state(0, [], [0, 1], 1), state(0, [], [0, 1], 2)]
        with self.assertRaisesRegex(TraceValidationError, 'impossible_transition'):
            validate_opposed_trace(raw(data))

    def test_initial_terminal_and_first_violation(self):
        self.reject(lambda d: d['states'].__setitem__(0, state(2, [1], [0], 0)), 'invalid_initial')
        self.reject(lambda d: d['states'].__setitem__(2, state(2, [1], [0], 2)), 'invalid_terminal')
        self.reject(lambda d: d['states'].append(state(0, [], [0, 1], 3)), 'violation_before_terminal')

    def test_indices_and_opaque_metadata(self):
        self.reject(lambda d: d['states'][1].pop('#meta'), 'partial_state_indices')
        self.reject(lambda d: d['states'][1]['#meta'].__setitem__('index', 3), 'noncontiguous')
        data = witness()
        for row in data['states']:
            row.pop('#meta')
        data['vars'].reverse()
        self.assertEqual(validate_opposed_trace(raw(data))['steps'], 2)

    def test_untrusted_json_and_resource_bounds(self):
        values = [b'', b'\xff', b'{} trailing', b'{"states":[],"states":[]}',
                  b'{"#meta":{"x":true}}', b'{"#meta":{"x":NaN}}',
                  b'{"#meta":{"x":1.0}}', b'[' * 2000 + b']' * 2000,
                  b' ' * (MAX_TRACE_BYTES + 1), b'{"x":123456789012345678901}',
                  raw(dict(witness(), extra={})), raw([])]
        for value in values:
            with self.subTest(value=value[:50]):
                with self.assertRaises(TraceValidationError):
                    validate_opposed_trace(value)

    def test_trace_length_bound(self):
        self.reject(lambda d: d['states'].pop(), 'state_count')
        self.reject(lambda d: d['states'].extend(deepcopy(d['states'])), 'state_count')


class RecorderControls(unittest.TestCase):
    def run_worker(self, data, *, partition_exit=0, opposed_exit=1):
        with tempfile.TemporaryDirectory() as temporary:
            scratch = Path(temporary)
            def invoke(name, args, timeout):
                opposed = name == 'quint-opposed'
                if opposed and data is not None:
                    (scratch / 'opposed.itf.json').write_bytes(data)
                return {'status': 'completed', 'exit_code': opposed_exit if opposed else partition_exit,
                        'stdout': '[violation]' if opposed else '[ok] No violation found',
                        'stderr': 'error: Invariant violated\n' if opposed else '',
                        'wall_ms': 1, 'child_cpu_ms': 1, 'cumulative_child_peak_kib': 1, 'timeout_seconds': 5}
            real_path = Path
            def mapped(*parts):
                if parts and parts[0] == '/scratch':
                    return scratch.joinpath(*parts[1:])
                return real_path(*parts)
            with patch.object(worker, 'Path', side_effect=mapped), \
                    patch.object(worker, 'measured', side_effect=lambda f, n, a, t: f(n, a, t)), \
                    patch.object(real_path, 'is_file', return_value=True):
                return worker.simulate(invoke)

    def test_complete_witness_bytes_are_retained(self):
        data = raw(witness())
        result = self.run_worker(data)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(bytes.fromhex(result['witness_itf_hex']), data)

    def test_terminal_only_evidence_missing_trace_and_recorder_disagreement_fail(self):
        for data in (None, raw({'states': witness()['states']}), raw({'states': [witness()['states'][-1]]})):
            with self.subTest(data=data):
                self.assertEqual(self.run_worker(data)['status'], 'failed')
        self.assertEqual(self.run_worker(raw(witness()), partition_exit=1)['status'], 'failed')
        self.assertEqual(self.run_worker(raw(witness()), opposed_exit=0)['status'], 'failed')


if __name__ == '__main__':
    unittest.main()
