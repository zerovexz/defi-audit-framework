"""Bind the proposed relationship checker to locally observed circuit bytes and fixed encoding."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import circom_relationship_worker as proposal
from r1cs_reference import BN254_FR, decode, matches_conservation
from tools.circom_relationships import BindingContext, RelationshipError, STATEMENT, require


SOURCE_PIN = '81ad748fc74823c173e15e3d957140d3071eca91ec2f312f0958306f3f794ab2'
SYMBOLS = b'1,1,0,main.total\n2,2,0,main.left\n3,3,0,main.right\n'


def negate_compressed_g1(raw):
    # gnark-crypto's pinned BN254 encoding uses 10/11 for the two compressed Y signs.
    # Pairing replay checks curve membership, canonicality and subgroup membership.
    require(type(raw) is bytes and len(raw) == 32 and raw[0] & 0xc0 in (0x80, 0xc0),
            'unsupported_compressed_g1_tag')
    return bytes([raw[0] ^ 0x40]) + raw[1:]


def bind_compiler(compiler, scratch=Path('/scratch'), models=Path('/models')):
    require(type(compiler) is dict and compiler.get('tool') == 'circom-r1cs'
            and compiler.get('status') == 'completed', 'circom_artifact_unavailable')
    for name, pin in (('r1cs', proposal.R1CS_PIN), ('sym', proposal.SYM_PIN)):
        path = scratch / ('Conservation.' + name)
        require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 4096,
                'compiler_artifact_file')
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == pin == compiler.get(name + '_sha256')
                and raw.hex() == compiler.get(name + '_hex'), 'compiler_artifact_bytes')
        if name == 'r1cs':
            field, constraints = decode(raw)
            require(field == BN254_FR and matches_conservation(field, constraints),
                    'compiler_equation_binding')
        else:
            require(raw == SYMBOLS, 'compiler_symbol_binding')
    require(sha256((models / 'Conservation.circom').read_bytes()).hexdigest() == SOURCE_PIN
            == compiler.get('source_sha256'), 'compiler_source_binding')
    result = dict(compiler, statement=deepcopy(STATEMENT))
    proposal.validate_compiler(result)
    return result


def execute(invoke, compiler):
    try:
        bound = bind_compiler(compiler)
    except (RelationshipError, OSError, ValueError, KeyError, TypeError) as error:
        return {'tool': 'circom-proof', 'status': 'blocked', 'code': 'compiler_binding_unavailable',
                'reason': str(error), 'outcomes': [], 'measurement_status': 'not_observed'}
    return proposal.execute(invoke, bound, BindingContext(BN254_FR, negate_compressed_g1))
