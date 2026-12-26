"""Synthetic relationship tests, not curve, prover or pairing tests.

The toy modulus and byte transform deliberately are NOT BN254 implementations.
All successful replay results below are mocks, not cryptographic observations.
"""
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.circom_relationships import (
    BindingContext, BindingUnavailable, RelationshipError,
    R1CS_PIN, SYM_PIN, STATEMENT, PUBLIC, VERDICTS,
    strict_json, validate_compiler, validate_proof, validate_replay,
)


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'proposed_circom_proof_worker',
    ROOT / 'research/advanced-program/engine-proposals/circom_proof_worker.py')
WORKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WORKER)


def toy_negation(raw):
    return bytes([raw[0] ^ 1]) + raw[1:]


CONTEXT = BindingContext(65537, toy_negation)


def compiler():
    return {'tool': 'circom-r1cs', 'status': 'completed',
            'r1cs_sha256': R1CS_PIN, 'sym_sha256': SYM_PIN,
            'statement': deepcopy(STATEMENT)}


def fixture():
    # Opaque synthetic points: replay is mocked. These are not valid curve points.
    constant = bytes(32)
    vk = (bytes([17]) * 288 + b'\x00\x00\x00\x02'
          + constant + bytes([23]) * 32 + bytes(8))

    def proof(seed):
        return (bytes([seed]) * 32 + bytes([41]) * 64
                + bytes([43]) * 32 + bytes(4) + constant)

    valid = proof(51)
    invalid = toy_negation(valid[:32]) + valid[32:]
    data = [
        ('valid', ['12', '7', '5'], 12, valid, 'verified'),
        ('wrong_public', ['12', '7', '5'], 13, valid, 'pairing_rejected'),
        ('invalid_proof', ['12', '7', '5'], 12, invalid, 'pairing_rejected'),
        ('wrong_equation', ['13', '7', '5'], 13, None, 'unsatisfied_constraint_0'),
        ('zero', ['0', '0', '0'], 0, proof(53), 'verified'),
        ('field_wrap', ['0', '65536', '1'], 0, proof(55), 'verified'),
        ('above_byte', ['256', '256', '0'], 256, proof(57), 'verified'),
    ]
    return {
        'r1cs_sha256': R1CS_PIN, 'sym_sha256': SYM_PIN, 'vk_hex': vk.hex(),
        'controls': [
            {'name': name, 'total_left_right': inputs, 'public': public,
             'proof_hex': '' if raw is None else raw.hex(), 'outcome': outcome}
            for name, inputs, public, raw, outcome in data
        ],
    }


def replay_for(payload):
    return {'input_sha256': sha256(payload).hexdigest(),
            'public': list(PUBLIC), 'verified': list(VERDICTS)}


def measured_result(value):
    return {'status': 'completed', 'exit_code': 0, 'stderr': '',
            'stdout': json.dumps(value), 'wall_ms': 1, 'child_cpu_ms': 2,
            'timeout_seconds': 5, 'cumulative_child_peak_kib': 4}


class Relationships(unittest.TestCase):
    def accept(self, proof=None, comp=None, context=CONTEXT):
        return validate_proof(fixture() if proof is None else proof,
                              compiler() if comp is None else comp, context)

    def reject(self, change, code=None):
        proof = fixture()
        change(proof)
        if code is None:
            with self.assertRaises(RelationshipError):
                self.accept(proof)
        else:
            with self.assertRaisesRegex(RelationshipError, code):
                self.accept(proof)

    def test_complete_relationships_and_exact_payload(self):
        proof = fixture()
        bound = self.accept(proof)
        validate_replay(replay_for(bound['payload']), bound['payload'])
        decoded = json.loads(bound['payload'])
        self.assertEqual(decoded['vk_hex'], proof['vk_hex'])
        self.assertEqual(len(decoded['proofs']), 6)
        self.assertEqual(decoded['proofs'][0], decoded['proofs'][1])
        self.assertEqual(bound['vk_sha256'], sha256(bytes.fromhex(proof['vk_hex'])).hexdigest())
        self.assertIsNone(bound['checks'][3]['proof_sha256'])
        self.assertEqual(len(bound['checks']), 7)
        self.assertLessEqual(len(bound['payload']), 8192)

    def test_compiler_bindings(self):
        for key, bad in (
            ('tool', 'another'), ('r1cs_sha256', '0' * 64),
            ('sym_sha256', '0' * 64), ('r1cs_sha256', 1),
            ('statement', {}), ('statement', None),
        ):
            with self.subTest(key=key, bad=bad):
                comp = compiler()
                comp[key] = bad
                with self.assertRaises(RelationshipError):
                    validate_compiler(comp)
        comp = compiler()
        del comp['statement']
        with self.assertRaisesRegex(BindingUnavailable, 'compiler_statement_unavailable'):
            validate_compiler(comp)
        comp = compiler()
        comp['status'] = 'failed'
        with self.assertRaises(BindingUnavailable):
            validate_compiler(comp)
        comp = compiler()
        comp['statement']['public'] = ['left']
        with self.assertRaises(RelationshipError):
            validate_compiler(comp)

    def test_receipt_bindings_and_fields(self):
        for field in ('r1cs_sha256', 'sym_sha256'):
            self.reject(lambda p, f=field: p.__setitem__(f, '0' * 64))
        self.reject(lambda p: p.__setitem__('extra', 1))
        self.reject(lambda p: p.pop('vk_hex'))
        self.reject(lambda p: p.__setitem__('controls', {}))
        self.reject(lambda p: p['controls'].pop())
        self.reject(lambda p: p['controls'].append(deepcopy(p['controls'][0])))
        self.reject(lambda p: p['controls'].reverse())
        self.reject(lambda p: p['controls'][1].__setitem__('name', 'valid'))
        self.reject(lambda p: p['controls'][0].__setitem__('extra', 1))
        self.reject(lambda p: p['controls'][0].pop('public'))

    def test_all_control_semantics(self):
        for index in range(7):
            with self.subTest(control=index, field='inputs'):
                self.reject(lambda p, i=index: p['controls'][i].__setitem__(
                    'total_left_right', ['99', '0', '0']), 'control_inputs')
            with self.subTest(control=index, field='public'):
                self.reject(lambda p, i=index: p['controls'][i].__setitem__(
                    'public', 999), 'control_public')
            with self.subTest(control=index, field='outcome'):
                self.reject(lambda p, i=index: p['controls'][i].__setitem__(
                    'outcome', 'unknown'), 'control_outcome')
        for bad in (True, 12.0, '12'):
            self.reject(lambda p, b=bad: p['controls'][0].__setitem__('public', b))
        self.reject(lambda p: p['controls'][0].__setitem__('total_left_right', [12, '7', '5']))
        self.reject(lambda p: p['controls'][0].__setitem__('total_left_right', ['012', '7', '5']))
        self.reject(lambda p: p['controls'][0].__setitem__('total_left_right', ('12', '7', '5')))
        self.reject(lambda p: p['controls'][5].__setitem__('total_left_right', ['0', '65537', '1']))
        self.reject(lambda p: p['controls'][6].__setitem__('total_left_right', ['255', '255', '0']))

    def test_proof_hex_policy(self):
        good = fixture()['controls'][0]['proof_hex']
        for bad in (None, 1, '', good[:-2], good + '00', 'gg' * 164,
                    'AB' * 164, ' ' + good[1:], '0x' + good[2:]):
            with self.subTest(bad=str(bad)[:30]):
                self.reject(lambda p, b=bad: p['controls'][0].__setitem__('proof_hex', b))
        self.reject(lambda p: p.__setitem__('vk_hex', '00' * 363))
        self.reject(lambda p: p.__setitem__('vk_hex', 'GG' * 364))
        self.reject(lambda p: p['controls'][3].__setitem__('proof_hex', good),
                    'unsatisfied_has_proof')

    def test_layout(self):
        def replace_vk(p, offset):
            raw = bytearray.fromhex(p['vk_hex'])
            raw[offset] ^= 1
            p['vk_hex'] = raw.hex()
        for offset in (288, 291, 356, 363):
            self.reject(lambda p, o=offset: replace_vk(p, o), 'vk_no_commitment_layout')
        for offset, code in ((128, 'proof_commitment_count'),
                             (132, 'proof_unused_point_binding')):
            def mutate(p, o=offset):
                raw = bytearray.fromhex(p['controls'][0]['proof_hex'])
                raw[o] ^= 1
                p['controls'][0]['proof_hex'] = raw.hex()
            self.reject(mutate, code)

    def test_reuse_and_exact_corruption(self):
        self.reject(lambda p: p['controls'][1].__setitem__(
            'proof_hex', p['controls'][4]['proof_hex']), 'wrong_public_proof_reuse')
        self.reject(lambda p: p['controls'][2].__setitem__(
            'proof_hex', p['controls'][4]['proof_hex']), 'invalid_proof_negation_relationship')
        for offset in (0, 31, 32, 95, 96, 127):
            def mutate(p, o=offset):
                raw = bytearray.fromhex(p['controls'][2]['proof_hex'])
                raw[o] ^= 2
                p['controls'][2]['proof_hex'] = raw.hex()
            self.reject(mutate, 'invalid_proof_negation_relationship')

    def test_adapter_absence_and_bad_results(self):
        with self.assertRaises(BindingUnavailable):
            self.accept(context=None)
        for ctx in (BindingContext(True, toy_negation),
                    BindingContext(256, toy_negation), BindingContext(65537, None)):
            with self.assertRaises(BindingUnavailable):
                self.accept(context=ctx)
        for transform in (lambda a: a, lambda a: b'', lambda a: a.hex()):
            with self.assertRaisesRegex(RelationshipError, 'negation_adapter_result'):
                self.accept(context=BindingContext(65537, transform))
        def fail(_):
            raise ValueError('synthetic failure')
        with self.assertRaisesRegex(RelationshipError, 'negation_adapter_failed'):
            self.accept(context=BindingContext(65537, fail))

    def test_replay_identity_types_and_verdicts(self):
        payload = self.accept()['payload']
        cases = [
            ('input_sha256', '0' * 64), ('input_sha256', None),
            ('public', [12, 12, 12, 0, 0, 256]),
            ('public', [12, 13, 12, False, 0, 256]),
            ('public', [12, 13, 12, 0, 0, 256.0]),
            ('verified', [1, False, False, True, True, True]),
            ('verified', [True, True, False, True, True, True]),
            ('verified', [True, False, False, True, True]),
            ('verified', 'true'),
        ]
        for field, bad in cases:
            result = replay_for(payload)
            result[field] = bad
            with self.subTest(field=field, bad=bad):
                with self.assertRaises(RelationshipError):
                    validate_replay(result, payload)
        result = replay_for(payload)
        result['extra'] = 1
        with self.assertRaises(RelationshipError):
            validate_replay(result, payload)
        with self.assertRaises(RelationshipError):
            validate_replay(replay_for(payload), payload + b'\n')

    def test_strict_json(self):
        self.assertEqual(strict_json('{"a":1}'), {'a': 1})
        for text in ('{"a":1,"a":2}', '{"a":{"b":1,"b":2}}',
                     '{"a":NaN}', '{"a":Infinity}', '{} trailing', '', None):
            with self.subTest(text=text):
                with self.assertRaises(RelationshipError):
                    strict_json(text)

    def test_same_public_private_witness_limit_is_explicit(self):
        # Transcript checks cannot establish which private witness generated two
        # proofs sharing public total=0. Do not falsely claim to reject this swap.
        proof = fixture()
        a, b = proof['controls'][4], proof['controls'][5]
        a['proof_hex'], b['proof_hex'] = b['proof_hex'], a['proof_hex']
        self.accept(proof)


class Worker(unittest.TestCase):
    def test_missing_bindings_and_statement_have_no_measurements(self):
        with patch.object(WORKER, '_measure') as measure:
            result = WORKER.execute(None, compiler())
            self.assertEqual(result['status'], 'blocked')
            self.assertEqual(result['code'], 'circom_binding_adapter_unavailable')
            self.assertEqual(result['outcomes'], [])
            self.assertEqual(result['measurement_status'], 'not_observed')
            self.assertIsNone(result['cumulative_child_peak_kib'])
            measure.assert_not_called()
            comp = compiler()
            del comp['statement']
            result = WORKER.execute(None, comp, CONTEXT)
            self.assertEqual(result['code'], 'compiler_statement_unavailable')

    def test_missing_binary(self):
        with patch.object(WORKER, '_runtime_ready', return_value=False), \
                patch.object(WORKER, '_measure') as measure:
            result = WORKER.execute(None, compiler(), CONTEXT)
            self.assertEqual(result['status'], 'unavailable')
            self.assertEqual(result['measurement_status'], 'not_observed')
            measure.assert_not_called()

    def test_successful_mocked_orchestration(self):
        captured = {}
        calls = []
        def write(payload):
            captured['payload'] = payload
            return Path('synthetic-replay.json')
        def measure(invoke, name, stdin):
            calls.append((name, stdin))
            if name == 'circom-groth16':
                self.assertIsNone(stdin)
                return measured_result(fixture())
            self.assertEqual(stdin, Path('synthetic-replay.json'))
            return measured_result(replay_for(captured['payload']))
        with patch.object(WORKER, '_runtime_ready', return_value=True), \
                patch.object(WORKER, '_write_payload', side_effect=write), \
                patch.object(WORKER, '_measure', side_effect=measure):
            result = WORKER.execute(None, compiler(), CONTEXT)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual([x[0] for x in calls], ['circom-groth16', 'circom-replay'])
        self.assertEqual(result['wall_ms'], 2)
        self.assertEqual(result['child_cpu_ms'], 4)
        self.assertEqual(result['timeout_seconds'], 10)
        self.assertEqual(result['cumulative_child_peak_kib'], 4)
        self.assertEqual(result['statement'], STATEMENT)
        self.assertEqual(result['replay_input_sha256'], sha256(captured['payload']).hexdigest())
        self.assertEqual(len(result['checks']), 7)

    def test_empty_outcomes_after_measurement_exception(self):
        with patch.object(WORKER, '_runtime_ready', return_value=True), \
                patch.object(WORKER, '_measure', side_effect=OSError('synthetic')):
            result = WORKER.execute(None, compiler(), CONTEXT)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['outcomes'], [])
        self.assertEqual(result['measurement_status'], 'not_observed')
        self.assertIsNone(result['wall_ms'])

    def test_malformed_measurements_and_runtime_results(self):
        cases = [None, {}, measured_result(fixture())]
        cases[-1]['exit_code'] = False
        for key, value in (
            ('wall_ms', True), ('wall_ms', -1), ('wall_ms', float('nan')),
            ('child_cpu_ms', None), ('timeout_seconds', float('inf')),
            ('cumulative_child_peak_kib', 1.5), ('status', 'timeout'),
            ('stderr', 'warning'), ('stderr', None), ('stdout', '{'),
            ('stdout', '{"a":1,"a":2}'),
        ):
            record = measured_result(fixture())
            record[key] = value
            cases.append(record)
        for record in cases:
            with self.subTest(record=record), \
                    patch.object(WORKER, '_runtime_ready', return_value=True), \
                    patch.object(WORKER, '_measure', return_value=record), \
                    patch.object(WORKER, '_write_payload') as write:
                result = WORKER.execute(None, compiler(), CONTEXT)
                self.assertEqual(result['status'], 'failed')
                write.assert_not_called()

    def test_bad_relationship_does_not_replay(self):
        proof = fixture()
        proof['controls'][1]['public'] = 12
        with patch.object(WORKER, '_runtime_ready', return_value=True), \
                patch.object(WORKER, '_measure', return_value=measured_result(proof)) as measure, \
                patch.object(WORKER, '_write_payload') as write:
            result = WORKER.execute(None, compiler(), CONTEXT)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['code'], 'control_public')
        self.assertEqual(measure.call_count, 1)
        write.assert_not_called()

    def test_replay_identity_failure(self):
        bad = replay_for(b'not-the-payload')
        with patch.object(WORKER, '_runtime_ready', return_value=True), \
                patch.object(WORKER, '_write_payload', return_value=Path('synthetic.json')), \
                patch.object(WORKER, '_measure', side_effect=[
                    measured_result(fixture()), measured_result(bad)]):
            result = WORKER.execute(None, compiler(), CONTEXT)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['code'], 'replay_input_identity')
        self.assertNotIn('checks', result)


if __name__ == '__main__':
    unittest.main()
