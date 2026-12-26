"""Reject circuit, statement and proof substitutions even with recomputed receipt digests."""
import copy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import circom_proof_evidence as proof
from foundation import Blocked
import model_scope


class CircomProofEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports = {job: json.loads((ROOT / f'runs/exports/{job}.json').read_bytes()) for job in proof.RUNS}

    def setUp(self):
        self.job = next(iter(proof.RUNS))
        self.report = copy.deepcopy(self.reports[self.job])
        self.observation = self.report['artifact']['observation']
        self.compiler = self.observation['tools'][1]
        self.tool = self.observation['tools'][2]
        self.data = json.loads(self.tool['outcomes'][0]['stdout'])
        self.replay = json.loads(self.tool['outcomes'][1]['stdout'])

    def reject_rehashed(self, code):
        self.tool['outcomes'][0]['stdout'] = json.dumps(self.data)
        self.tool['outcomes'][1]['stdout'] = json.dumps(self.replay)
        digest = sha256(json.dumps(self.report['artifact'], sort_keys=True).encode()).hexdigest()
        self.report['evidence_hash'] = digest
        with self.assertRaisesRegex(Blocked, code):
            proof.grade(ROOT, self.report, self.job, digest)

    def test_both_archived_runs_pass_with_distinct_keys_and_seven_labels(self):
        result = proof.published(ROOT, self.reports.__getitem__)
        self.assertEqual(len(result['checks']), 7)
        self.assertNotEqual(result['vk_sha256'], result['repeat']['vk_sha256'])
        self.assertEqual(result['r1cs_sha256'], '955fab3698cae177d94d4fd5c4c989708707e81159c4d0244a9f02499069a177')

    def test_profile_requires_its_pinned_compiler_in_module_q(self):
        for modules, engines in [(['Q'], ['circom-proof']), (['P'], ['circom-proof']),
                                 (['Q', 'P'], ['circuit', 'circom-proof']),
                                 (['Q'], ['circuit', 'gnark', 'circom-proof'])]:
            with self.subTest(modules=modules, engines=engines), self.assertRaises(Blocked):
                model_scope.selection(modules, engines)

    def test_changed_digest_and_unverified_receipt_are_rejected(self):
        self.report['artifact_verified'] = False
        with self.assertRaisesRegex(Blocked, 'receipt_mismatch'):
            proof.grade(ROOT, self.report, self.job, proof.RUNS[self.job])
        self.report['artifact_verified'] = True
        self.compiler['wall_ms'] += 1
        with self.assertRaisesRegex(Blocked, 'receipt_mismatch'):
            proof.grade(ROOT, self.report, self.job, proof.RUNS[self.job])

    def test_scope_and_boolean_containment_must_match(self):
        self.report['scope']['project'] = 'different-proof'
        self.reject_rehashed('scope_mismatch')
        self.report['scope']['project'] = 'astra-circom-proof'
        self.observation['containment']['egress_denied'] = 1
        self.reject_rehashed('scope_mismatch')

    def test_circuit_bytes_and_public_wire_labels_are_bound(self):
        raw = self.compiler['r1cs_hex']
        self.compiler['r1cs_hex'] = raw[:-2] + 'ff'
        self.reject_rehashed('circuit_mismatch')
        self.compiler['r1cs_hex'] = raw
        self.compiler['sym_hex'] = self.compiler['sym_hex'].replace(b'main.total'.hex(), b'main.other'.hex())
        self.reject_rehashed('circuit_mismatch')

    def test_polynomial_control_cannot_be_skipped(self):
        self.compiler['checks'][-1]['valid'] = False
        self.reject_rehashed('compilation_mismatch')

    def test_missing_control_or_invalid_witness_proof_is_rejected(self):
        row = self.data['controls'].pop()
        self.reject_rehashed('control_count')
        self.data['controls'].append(row)
        self.data['controls'][3]['proof_hex'] = self.data['controls'][0]['proof_hex']
        self.reject_rehashed('invalid_equation')

    def test_wrong_public_must_use_the_same_valid_proof(self):
        self.data['controls'][1]['proof_hex'] = self.data['controls'][4]['proof_hex']
        self.reject_rehashed('relationship_mismatch')

    def test_invalid_proof_can_only_negate_the_first_point(self):
        self.data['controls'][2]['proof_hex'] = self.data['controls'][0]['proof_hex']
        self.reject_rehashed('relationship_mismatch')

    def test_field_and_256_controls_reject_hidden_range_changes(self):
        self.data['controls'][-1]['total_left_right'] = ['255', '255', '0']
        self.reject_rehashed('control_mismatch')

    def test_pairing_receipt_is_bound_to_public_values_and_submitted_bytes(self):
        original = copy.deepcopy(self.replay)
        for field, value in [('verified', [True] * 6), ('public', [12, 12, 12, 0, 0, 256]),
                             ('input_sha256', '0' * 64)]:
            with self.subTest(field=field):
                self.replay = dict(original, **{field: value})
                self.reject_rehashed('replay_mismatch')

    def test_duplicate_json_fields_and_changed_binary_are_rejected(self):
        raw = self.tool['outcomes'][0]['stdout']
        self.tool['outcomes'][0]['stdout'] = raw[:-2] + ',"vk_hex":"00"}'
        digest = sha256(json.dumps(self.report['artifact'], sort_keys=True).encode()).hexdigest()
        self.report['evidence_hash'] = digest
        with self.assertRaisesRegex(Blocked, 'duplicate_field'):
            proof.grade(ROOT, self.report, self.job, digest)
        self.tool['source']['circom-groth16'] = '0' * 64
        self.reject_rehashed('runtime_mismatch')
