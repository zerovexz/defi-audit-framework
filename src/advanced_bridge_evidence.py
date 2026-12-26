"""Qualify complete two-book bridge snapshots independently of scalar workflow checks."""
from hashlib import sha256

from ethereum_hash import keccak
from foundation import Blocked
from advanced_financial_evidence import ACTION, comparison, dynamic, linear, logs, sequence, word

STATE = '0x' + keccak(b'BridgeState(uint256,bool,uint256[])').hex()


def inspect(tool, scenario, inputs):
    count = len(scenario['actions'])
    states, actions, events, emitter = {}, {}, [], None
    for row in logs(tool):
        if row['topics'] not in ([STATE], [ACTION]):
            continue
        address = row['address']
        if emitter is None:
            emitter = address
        if address != emitter:
            raise Blocked('bridge_observer_changed')
        text = row['data']
        if type(text) is not str or not text.startswith('0x') or len(text) > 8194:
            raise Blocked('bridge_event_encoding')
        data = bytes.fromhex(text[2:])
        step = word(data, 0)
        if not 1 <= step <= count:
            raise Blocked('bridge_step_out_of_scope')
        if row['topics'] == [STATE]:
            phase = word(data, 1)
            if (phase not in (0, 1) or (step, phase) in states or len(data) != 33 * 32
                    or word(data, 2) != 96 or word(data, 3) != 29):
                raise Blocked('bridge_snapshot_shape')
            states[step, phase] = {'values': [word(data, i) for i in range(4, 33)]}
            events.append((step, 'after' if phase else 'before'))
        else:
            if step in actions or word(data, 1) >= 2**160 or word(data, 3) not in (0, 1):
                raise Blocked('bridge_action_shape')
            payload, returned = dynamic(data, 2, 5), dynamic(data, 4, 5)
            first_size = 32 + ((len(payload) + 31) // 32) * 32
            last_size = 32 + ((len(returned) + 31) // 32) * 32
            if word(data, 2) != 160 or word(data, 4) != 160 + first_size or len(data) != 160 + first_size + last_size:
                raise Blocked('bridge_action_noncanonical_abi')
            actions[step] = {'actor': f'{word(data, 1):040x}', 'input': payload.hex(),
                             'committed': bool(word(data, 3)), 'returned': returned.hex()}
            events.append((step, 'action'))
    if events != [(step, kind) for step in range(1, count + 1) for kind in ('before', 'action', 'after')]:
        raise Blocked('bridge_event_order_incomplete')
    differences = []
    owner = emitter.removeprefix('0x')
    unauthorized = {actions[step]['actor'] for step, row in enumerate(scenario['actions'], 1)
                    if not row['input']['authorized']}
    if owner in unauthorized or len(unauthorized) > 1:
        raise Blocked('bridge_actor_scope')
    for step, (expected, payload) in enumerate(zip(scenario['actions'], inputs, strict=True), 1):
        action = actions[step]
        comparison(differences, step, 'before', states[step, 0]['values'], expected['before'])
        comparison(differences, step, 'after', states[step, 1]['values'], expected['after'])
        comparison(differences, step, 'input', action['input'], payload)
        if expected['input']['authorized']:
            comparison(differences, step, 'actor', action['actor'], owner)
        comparison(differences, step, 'committed', action['committed'], expected['accepted'])
        if action['committed']:
            comparison(differences, step, 'returned', action['returned'], '')
        elif not action['returned']:
            differences.append({'step': step, 'field': 'missing_rejection_data'})
    units = ['tick-unit', 'status', 'domain-unit', 'domain-unit', 'tick-unit', 'base-unit',
             'base-unit', 'base-unit', 'base-unit', 'base-unit', 'base-unit', 'base-unit']
    units += ['status', 'account-index', 'base-unit', 'nonce-unit', 'tick-unit', 'status', 'base-unit', 'base-unit'] * 2
    units += ['base-unit']
    checks = [linear('physical-base-conservation', 'base-unit', 200, [(6, 1), (7, 1), (8, 1)]),
              linear('representation-supply', 'base-unit', 0, [(9, 1), (10, 1), (11, -1)]),
              linear('quarantine-total', 'base-unit', 0, [(18, 1), (26, 1), (9, -1)]),
              linear('active-total', 'base-unit', 0, [(19, 1), (27, 1), (10, -1)])]
    generic = sequence(states, actions, [row['input']['kind'] for row in scenario['actions']],
                       units, checks, stored_width=29)
    return {'schema': 1, 'status': 'verified' if not differences and generic['status'] == 'satisfied' else 'mismatch',
            'transitions': count, 'state_snapshots': len(states), 'scalar_state_comparisons': 2 * count * 29,
            'differences': differences, 'sequence_properties': generic,
            'raw_log_sha256': sha256(tool['stdout'].encode()).hexdigest(),
            'limits': ['Recorded 29-field accounting schema; immutable deployment addresses and arbitrary storage are outside it.',
                       'Two same-VM books, trusted canonical decision and virtual clock; no real-chain finality or durable-process attestation.']}
