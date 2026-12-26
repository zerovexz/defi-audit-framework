"""Exact polynomial certificates and full-state runtime comparison for the stable pool policy."""
from hashlib import sha256
from math import isqrt

from ethereum_hash import keccak
from foundation import Blocked
from advanced_financial_evidence import ACTION, comparison, dynamic, linear, logs, sequence, word

STATE = '0x' + keccak(b'StableState(uint256,bool,uint256[])').hex()


def polynomial(d, x, y):
    return d**3 + 4*x*y*(199*d-200*(x+y))


def positive_root_ceiling(d, x):
    # Solve 800*x*z^2 + 4*x*(200*x-199*d)*z - d^3 = 0 using integer square root.
    a, b = 800*x, 4*x*(200*x-199*d)
    discriminant = b*b+4*a*d**3
    root = isqrt(discriminant)
    z = max(1, (-b+root)//(2*a))
    if polynomial(d, x, z) > 0:
        z += 1
    if polynomial(d, x, z) > 0 or polynomial(d, x, z-1) <= 0:
        raise Blocked('stable_quadratic_root_disagreement')
    return z


def certificates(frozen):
    count = 0
    for row in frozen['actions']:
        for certificate in row['certificates']:
            count += 1
            if certificate['kind'] == 'D':
                d, x, y = [certificate[key] for key in ('d', 'x', 'y')]
                if (not 0 < x <= 10**9 or not 0 < y <= 10**9 or not 0 <= d <= x+y
                        or not polynomial(d, x, y) <= 0 < polynomial(d+1, x, y)
                        or certificate['p_d'] != polynomial(d, x, y) or certificate['p_next'] != polynomial(d+1, x, y)):
                    raise Blocked('stable_D_certificate')
            elif certificate['kind'] == 'z':
                d, x, z = [certificate[key] for key in ('d', 'input_reserve', 'z')]
                if (positive_root_ceiling(d, x) != z or certificate['p_previous'] != polynomial(d, x, z-1)
                        or certificate['p_z'] != polynomial(d, x, z)):
                    raise Blocked('stable_z_certificate')
            else:
                raise Blocked('stable_certificate_kind')
    for row in frozen['actions']:
        for side in ('before', 'after'):
            s = row[side]
            if s[0] and not polynomial(s[2], s[4], s[5]) <= 0 < polynomial(s[2]+1, s[4], s[5]):
                raise Blocked('stable_snapshot_invariant_certificate')
    return {'certificates': count, 'method': 'Independent polynomial residual signs; swap root also uses integer quadratic formula.'}


def inspect(tool, frozen, inputs):
    count = len(frozen['actions'])
    states, actions, events, emitter = {}, {}, [], None
    for row in logs(tool):
        if row['topics'] not in ([STATE], [ACTION]):
            continue
        if emitter is None:
            emitter = row['address']
        if row['address'] != emitter:
            raise Blocked('stable_observer_changed')
        data = bytes.fromhex(row['data'].removeprefix('0x'))
        step = word(data, 0)
        if row['topics'] == [STATE]:
            phase = word(data, 1)
            if (phase not in (0, 1) or (step, phase) in states or not 0 <= step <= count
                    or len(data) != 27*32 or word(data, 2) != 96 or word(data, 3) != 23):
                raise Blocked('stable_snapshot_shape')
            states[step, phase] = {'values': [word(data, i) for i in range(4, 27)]}
            events.append((step, 'after' if phase else 'before'))
        else:
            if step in actions or not 1 <= step <= count or word(data, 1) >= 2**160 or word(data, 3) not in (0, 1):
                raise Blocked('stable_action_shape')
            actions[step] = {'actor': f'{word(data, 1):040x}', 'input': dynamic(data, 2, 5).hex(),
                             'committed': bool(word(data, 3)), 'returned': dynamic(data, 4, 5).hex()}
            events.append((step, 'action'))
    if events != [(0, 'before'), *[(step, kind) for step in range(1, count+1) for kind in ('before', 'action', 'after')]]:
        raise Blocked('stable_event_order_incomplete')
    differences = []
    actors = {}
    for step, expected in enumerate(frozen['actions'], 1):
        name = expected['input']['actor']
        actors.setdefault(name, actions[step]['actor'])
    if set(actors) != {'A', 'B', 'T'} or len(set(actors.values())) != 3:
        raise Blocked('stable_actor_alias')
    comparison(differences, 0, 'initial', states[0, 0]['values'], frozen['initial'])
    for step, (expected, payload) in enumerate(zip(frozen['actions'], inputs, strict=True), 1):
        observed = actions[step]
        for side, phase in (('before', 0), ('after', 1)):
            comparison(differences, step, side, states[step, phase]['values'], expected[side])
        comparison(differences, step, 'input', observed['input'], payload)
        comparison(differences, step, 'actor', observed['actor'], actors[expected['input']['actor']])
        comparison(differences, step, 'committed', observed['committed'], expected['accepted'])
        if observed['committed']:
            comparison(differences, step, 'returned', observed['returned'], '')
        elif not observed['returned']:
            differences.append({'step': step, 'field': 'missing_rejection_data'})
    units = ['status', 'amplification-unit', 'invariant-unit', 'share-unit']
    units += ['asset-x', 'asset-y']*2+['share-unit']*2+['asset-x', 'asset-y']*6+['amplification-unit']
    checks = [linear('share-supply', 'share-unit', 0, [(8, 1), (9, 1), (3, -1)])]
    for offset, asset in enumerate(('x', 'y')):
        checks += [linear(asset+'-physical', 'asset-'+asset, 30000, [(i+offset, 1) for i in (14, 16, 18, 20)]),
                   linear(asset+'-custody', 'asset-'+asset, 0, [(4+offset, 1), (6+offset, 1), (20+offset, -1)]),
                   linear(asset+'-credits', 'asset-'+asset, 0, [(10+offset, 1), (12+offset, 1), (6+offset, -1)])]
    generic = sequence(states, actions, [row['input']['kind'] for row in frozen['actions']], units, checks, stored_width=23)
    return {'schema': 1, 'status': 'verified' if not differences and generic['status'] == 'satisfied' else 'mismatch',
            'transitions': count, 'state_snapshots': len(states), 'differences': differences,
            'sequence_properties': generic, 'root_certificates': certificates(frozen),
            'raw_log_sha256': sha256(tool['stdout'].encode()).hexdigest(),
            'limits': ['Fixed two-asset policy with A=100 and positive reserves; no production Curve equivalence.',
                       'Complete23-field financial schema excludes allowance mappings and arbitrary contract storage.']}
