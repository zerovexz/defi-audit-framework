"""Grade the fixed Circom compilation, imported proving run and separate pairing receipt."""
from hashlib import sha256
import json
import struct

import circuit_source_evidence as source
from foundation import Blocked
import model_scope


RUNS = {
    'd8880b5166c0478f899b22061fc54ca1': 'c7da9070a48a26f7773b53ffd6c80025450a0f53b37a5735737b561f415e5e6b',
    '67a2192500cf4e2f914e5df32ef207e7': '742dd795c0aa3cc03599110ce254a59d2d5011678905ccb7059fea728b47a3ce',
}
CONTAINMENT = {'egress_denied', 'host_paths_hidden', 'immutable_input', 'limits',
               'no_inherited_environment', 'scratch_writable', 'unprivileged_pid_namespace'}
BINARIES = {
    'circom': '85342c7ff332d948df7c0c50ecf201e6129349aef550ce873f3c811b79fe53a3',
    'circom-groth16': '6c056d25171b53d289aa505e8f3db105b788ebfbef644defe8eb062e7b41f4f5',
    'circom-replay': '23d2c850ded079ff18e60d95d2439360e73c549b6abb9b08226ed646d733c970',
}
LIMITATIONS = ('One Circom BN254 field equation with manual witnesses, ephemeral setup and a separate pairing '
               'replay sharing gnark-crypto. No integer range or production setup assurance.')
FIELD = 21888242871839275222246405745257275088548364400416034343698204186575808495617
SYMBOLS = b'1,1,0,main.total\n2,2,0,main.left\n3,3,0,main.right\n'
CONTROLS = (
    ('valid', 12, 7, 5, 12, 'verified'),
    ('wrong_public', 12, 7, 5, 13, 'pairing_rejected'),
    ('invalid_proof', 12, 7, 5, 12, 'pairing_rejected'),
    ('wrong_equation', 13, 7, 5, 13, 'unsatisfied_constraint_0'),
    ('zero', 0, 0, 0, 0, 'verified'),
    ('field_wrap', 0, FIELD - 1, 1, 0, 'verified'),
    ('above_byte', 256, 256, 0, 256, 'verified'),
)


def expected_artifacts():
    # Construct the exact three sections independently of both decoders. A=B=0, C=total-left-right.
    header = struct.pack('<I32sIIIIQI', 32, FIELD.to_bytes(32, 'little'), 4, 0, 1, 2, 4, 1)
    forms = struct.pack('<III', 0, 0, 3) + b''.join(
        struct.pack('<I32s', wire, coefficient.to_bytes(32, 'little'))
        for wire, coefficient in enumerate((1, FIELD - 1, FIELD - 1), 1))
    sections = [(2, forms), (1, header), (3, struct.pack('<4Q', 0, 1, 2, 3))]
    raw = struct.pack('<4sII', b'r1cs', 1, 3) + b''.join(
        struct.pack('<IQ', kind, len(data)) + data for kind, data in sections)
    return {'r1cs': raw, 'sym': SYMBOLS}


def same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise Blocked('proof_duplicate_field')
    return dict(pairs)


def octets(text, length):
    if not isinstance(text, str) or len(text) != length * 2:
        raise Blocked('proof_encoding_mismatch')
    raw = bytes.fromhex(text)
    if raw.hex() != text:
        raise Blocked('proof_encoding_mismatch')
    return raw


def grade_compiler(compiler, proof, transcript):
    for name, raw in expected_artifacts().items():
        field = name + '_sha256'
        if (compiler[name + '_hex'] != raw.hex()
                or any(row[field] != sha256(raw).hexdigest() for row in (compiler, proof, transcript))):
            raise Blocked('proof_circuit_mismatch')
    controls = [('valid_witness', True), ('wrong_public', False), ('wrong_equation', False),
                ('zero_boundary', True), ('field_wrap_is_not_integer_range_checked', True),
                ('polynomial_identity', True)]
    expected = [{'property': source.PROPERTY if name == 'polynomial_identity' else 'Q12-R1CS-CONSERVE',
                 'control': name, 'expected': valid, 'valid': valid} for name, valid in controls]
    if (compiler['source_sha256'] != source.SOURCE_DIGEST or compiler['version'] != 'circom compiler 2.2.3'
            or not same([compiler['constraints'], compiler['public_inputs']], [1, 1])
            or compiler['field'] != 'BN254 scalar field' or not same(compiler['checks'], expected)):
        raise Blocked('proof_compilation_mismatch')


def grade_controls(tool, data, replay):
    vk = octets(data['vk_hex'], 364)
    infinity = b'\x40' + bytes(31)
    if (tool['vk_sha256'] != sha256(vk).hexdigest() or vk[288:324] != b'\0\0\0\2' + infinity
            or vk[324:356] == infinity or vk[356:] != bytes(8)):
        raise Blocked('proof_key_mismatch')
    if len(data['controls']) != len(CONTROLS):
        raise Blocked('proof_control_count')
    proofs, checks, public, verdicts = [], [], [], []
    for row, (name, total, left, right, supplied, decision) in zip(data['controls'], CONTROLS):
        expected = {'name': name, 'total_left_right': list(map(str, (total, left, right))),
                    'public': supplied, 'outcome': decision, 'proof_hex': row['proof_hex']}
        if not same(row, expected):
            raise Blocked('proof_control_mismatch')
        checks.append({'property': 'Q28-CIRCOM-GROTH16', 'control': name, 'outcome': decision})
        if (left + right) % FIELD != total:
            if row['proof_hex'] != '' or decision != 'unsatisfied_constraint_0':
                raise Blocked('proof_invalid_equation')
            continue
        proof = octets(row['proof_hex'], 164)
        if proof[128:] != bytes(4) + infinity or any(proof[i] < 128 for i in (0, 32, 96)):
            raise Blocked('proof_encoding_mismatch')
        proofs.append(proof)
        public.append(supplied)
        verdicts.append(supplied == total and name != 'invalid_proof')
    # Only the compressed sign bit of A changes in the invalid proof.
    if (proofs[1] != proofs[0] or proofs[2] != bytes([proofs[0][0] ^ 0x40]) + proofs[0][1:]
            or len(set(proofs)) != 5 or not same(tool['checks'], checks)):
        raise Blocked('proof_relationship_mismatch')
    payload = json.dumps({'vk_hex': vk.hex(), 'proofs': [proof.hex() for proof in proofs]},
                         separators=(',', ':')).encode('ascii')
    if not same(replay, {'input_sha256': sha256(payload).hexdigest(), 'public': public, 'verified': verdicts}):
        raise Blocked('proof_replay_mismatch')
    return [check['control'] for check in checks]


def grade(root, report, job, digest):
    artifact = report['artifact']
    obs = artifact['observation']
    if (report['id'] != job or artifact['id'] != job or report['artifact_verified'] is not True
            or report['evidence_hash'] != digest or sha256(json.dumps(artifact, sort_keys=True).encode()).hexdigest() != digest
            or any(row['status'] != 'completed' or row['code'] != 'model_suite_verified' for row in (report, artifact, obs))):
        raise Blocked('proof_receipt_mismatch')
    engines = ['circuit', 'circom-proof']
    expected = model_scope.scope(root, 'astra-circom-proof', ['Q'], engines)
    if (not same(report['scope'], expected) or obs['model_selection'] != {'modules': ['Q'], 'engines': engines}
            or not same(obs['containment'], dict.fromkeys(CONTAINMENT, True)) or obs['solver_disagreements'] != []):
        raise Blocked('proof_scope_mismatch')
    if ([t['tool'] for t in obs['tools']] != ['fraction-models', 'circom-r1cs', 'circom-proof']
            or any(t['status'] != 'completed' for t in obs['tools'])):
        raise Blocked('proof_tool_mismatch')
    _, compiler, proof = obs['tools']
    if (proof['source'] != BINARIES or proof['code'] != 'circom_proof_observed'
            or proof['version'] != 'gnark 0.16.5 / BN254 Groth16'
            or [x['tool'] for x in proof['outcomes']] != ['circom-groth16', 'circom-replay']
            or any(x['status'] != 'completed' or not same(x['exit_code'], 0) or x['stderr'] != ''
                   for x in [compiler, *proof['outcomes']])):
        raise Blocked('proof_runtime_mismatch')
    data, replay = [json.loads(x['stdout'], object_pairs_hook=unique) for x in proof['outcomes']]
    grade_compiler(compiler, proof, data)
    checks = grade_controls(proof, data, replay)
    return {'job': job, 'sha256': digest, 'status': 'verified', 'property': 'Q28-CIRCOM-GROTH16',
            'requirement': source.REQUIREMENT, 'checks': checks, 'limitations': LIMITATIONS,
            'r1cs_sha256': proof['r1cs_sha256'], 'sym_sha256': proof['sym_sha256'], 'vk_sha256': proof['vk_sha256']}


def published(root, read_job):
    first, second = [grade(root, read_job(job), job, digest) for job, digest in RUNS.items()]
    if first['vk_sha256'] == second['vk_sha256']:
        raise Blocked('proof_setup_reused')
    return dict(first, repeat={k: second[k] for k in ('job', 'sha256', 'vk_sha256')})
