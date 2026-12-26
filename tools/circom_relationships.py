"""Strict transcript relationships; point canonicality and pairings belong to replay.

BindingContext is a trusted local dependency, not transcript-supplied evidence.
The packet does not contain the implementations of fr.Modulus or G1.Bytes.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Callable


R1CS_PIN = '955fab3698cae177d94d4fd5c4c989708707e81159c4d0244a9f02499069a177'
SYM_PIN = 'c1b04395c779964356d510ed2f32f4e4ec738a2b981c4c61ac7638e889607095'

# Proposed compiler metadata contract. The equation is an inferred interpretation
# of the controls, not a fresh inspection of the unavailable R1CS artifact.
STATEMENT = {
    'field': 'BN254/fr.Modulus()',
    'public': ['total'],
    'secret': ['left', 'right'],
    'equation': 'left + right = total (mod fr.Modulus())',
    'scope': 'field relation; no integer-conservation or byte-bound claim',
}
NAMES = ('valid', 'wrong_public', 'invalid_proof', 'wrong_equation',
         'zero', 'field_wrap', 'above_byte')
PUBLIC = (12, 13, 12, 0, 0, 256)
VERDICTS = (True, False, False, True, True, True)
RECORD_FIELDS = {'name', 'total_left_right', 'public', 'proof_hex', 'outcome'}


class RelationshipError(ValueError):
    pass


class BindingUnavailable(RelationshipError):
    pass


@dataclass(frozen=True)
class BindingContext:
    scalar_modulus: int
    negate_g1: Callable[[bytes], bytes]


def require(condition, code):
    if not condition:
        raise RelationshipError(code)


def require_context(context):
    if context is None:
        raise BindingUnavailable('circom_binding_adapter_unavailable')
    if (type(context) is not BindingContext
            or type(context.scalar_modulus) is not int
            or context.scalar_modulus <= 256
            or not callable(context.negate_g1)):
        raise BindingUnavailable('circom_binding_adapter_invalid')
    return context


def exact(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return (actual.keys() == expected.keys()
                and all(exact(actual[k], expected[k]) for k in expected))
    if type(expected) is list:
        return len(actual) == len(expected) and all(
            exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def object_fields(value, fields, code):
    require(type(value) is dict and set(value) == set(fields), code)


def strict_json(text):
    require(type(text) is str, 'json_text_type')

    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'duplicate_json_key')
            result[key] = value
        return result

    def constant(_):
        raise RelationshipError('nonfinite_json_number')

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)
    except (ValueError, TypeError, RecursionError) as exc:
        if isinstance(exc, RelationshipError):
            raise
        raise RelationshipError('invalid_json') from exc


def hex_bytes(value, size, code):
    require(type(value) is str and len(value) == size * 2, code)
    require(all(c in '0123456789abcdef' for c in value), code)
    return bytes.fromhex(value)


def validate_compiler(compiler):
    require(type(compiler) is dict, 'compiler_type')
    require(compiler.get('tool') == 'circom-r1cs', 'compiler_tool')
    if compiler.get('status') != 'completed':
        raise BindingUnavailable('circom_artifact_unavailable')
    require(type(compiler.get('r1cs_sha256')) is str
            and compiler['r1cs_sha256'] == R1CS_PIN, 'compiler_r1cs_binding')
    require(type(compiler.get('sym_sha256')) is str
            and compiler['sym_sha256'] == SYM_PIN, 'compiler_sym_binding')
    if 'statement' not in compiler:
        raise BindingUnavailable('compiler_statement_unavailable')
    require(exact(compiler['statement'], STATEMENT), 'compiler_statement_binding')


def validate_proof(proof, compiler, context=None):
    validate_compiler(compiler)
    context = require_context(context)
    object_fields(proof, {'r1cs_sha256', 'sym_sha256', 'vk_hex', 'controls'},
                  'receipt_fields')
    for field in ('r1cs_sha256', 'sym_sha256'):
        require(type(proof[field]) is str and proof[field] == compiler[field],
                'receipt_' + field)
    vk = hex_bytes(proof['vk_hex'], 364, 'vk_hex')
    require(vk[288:292] == b'\x00\x00\x00\x02' and vk[356:] == bytes(8),
            'vk_no_commitment_layout')
    rows = proof['controls']
    require(type(rows) is list and len(rows) == len(NAMES), 'control_count')
    wrap = str(context.scalar_modulus - 1)
    expected = (
        (['12', '7', '5'], 12, 'verified'),
        (['12', '7', '5'], 13, 'pairing_rejected'),
        (['12', '7', '5'], 12, 'pairing_rejected'),
        (['13', '7', '5'], 13, 'unsatisfied_constraint_0'),
        (['0', '0', '0'], 0, 'verified'),
        (['0', wrap, '1'], 0, 'verified'),
        (['256', '256', '0'], 256, 'verified'),
    )
    encoded = []
    for index, (row, (inputs, public, outcome)) in enumerate(zip(rows, expected)):
        object_fields(row, RECORD_FIELDS, 'control_fields')
        require(type(row['name']) is str and row['name'] == NAMES[index],
                'control_identity')
        require(exact(row['total_left_right'], inputs), 'control_inputs')
        require(type(row['public']) is int and row['public'] == public,
                'control_public')
        require(type(row['outcome']) is str and row['outcome'] == outcome,
                'control_outcome')
        if index == 3:
            require(type(row['proof_hex']) is str and row['proof_hex'] == '',
                    'unsatisfied_has_proof')
            encoded.append(None)
            continue
        raw = hex_bytes(row['proof_hex'], 164, 'proof_hex')
        require(raw[128:132] == bytes(4), 'proof_commitment_count')
        # Replay independently requires both fields to be canonical infinity.
        require(raw[132:] == vk[292:324], 'proof_unused_point_binding')
        encoded.append(raw)
    require(encoded[1] == encoded[0], 'wrong_public_proof_reuse')
    try:
        negative = context.negate_g1(encoded[0][:32])
    except Exception as exc:
        raise RelationshipError('negation_adapter_failed') from exc
    require(type(negative) is bytes and len(negative) == 32
            and negative != encoded[0][:32], 'negation_adapter_result')
    require(encoded[2] == negative + encoded[0][32:],
            'invalid_proof_negation_relationship')
    submitted = [row for row in rows if row['name'] != 'wrong_equation']
    payload = json.dumps(
        {'vk_hex': proof['vk_hex'], 'proofs': [r['proof_hex'] for r in submitted]},
        separators=(',', ':'), ensure_ascii=True).encode('ascii')
    require(len(payload) <= 8192, 'replay_payload_size')
    return {
        'payload': payload,
        'vk_sha256': sha256(vk).hexdigest(),
        'checks': [
            {'property': 'Q28-CIRCOM-GROTH16', 'control': row['name'],
             'total_left_right': list(row['total_left_right']),
             'public': row['public'], 'outcome': row['outcome'],
             'proof_sha256': (None if raw is None else sha256(raw).hexdigest())}
            for row, raw in zip(rows, encoded)
        ],
    }


def validate_replay(replay, payload):
    object_fields(replay, {'input_sha256', 'public', 'verified'}, 'replay_fields')
    require(type(payload) is bytes, 'replay_payload_type')
    require(type(replay['input_sha256']) is str
            and replay['input_sha256'] == sha256(payload).hexdigest(),
            'replay_input_identity')
    require(exact(replay['public'], list(PUBLIC)), 'replay_public')
    require(exact(replay['verified'], list(VERDICTS)), 'replay_verdicts')
