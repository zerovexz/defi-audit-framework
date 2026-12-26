"""Grade direct-book authorization using exact caller, calldata, rejection and state observations."""
from hashlib import sha256

from advanced_financial_evidence import comparison, dynamic, logs, word
from ethereum_hash import keccak
from foundation import Blocked

STATE = '0x' + keccak(b'BookState(uint256,bool,uint256[])').hex()
PROBE = '0x' + keccak(b'BookProbe(uint256,uint256,bool,address,address,address,address,address,bytes,bool,bytes)').hex()


def inspect(tool, frozen):
    states, probes, events, emitter = {}, {}, [], None
    count = len(frozen['probes'])
    for row in logs(tool):
        if row['topics'] not in ([STATE], [PROBE]):
            continue
        if emitter is None:
            emitter = row['address']
        if row['address'] != emitter:
            raise Blocked('book_guard_observer_changed')
        data = bytes.fromhex(row['data'].removeprefix('0x'))
        step = word(data, 0)
        if not 1 <= step <= count:
            raise Blocked('book_guard_probe_index')
        if row['topics'] == [STATE]:
            phase = word(data, 1)
            if (phase not in (0, 1) or (step, phase) in states or len(data) != 33*32
                    or word(data, 2) != 96 or word(data, 3) != 29):
                raise Blocked('book_guard_snapshot_shape')
            states[step, phase] = [word(data, index) for index in range(4, 33)]
            events.append((step, 'after' if phase else 'before'))
        else:
            if (step in probes or word(data, 2) not in (0, 1) or word(data, 9) not in (0, 1)
                    or any(not 0 < word(data, i) < 2**160 for i in range(3, 8))):
                raise Blocked('book_guard_probe_shape')
            probes[step] = {'method': word(data, 1), 'outsider': bool(word(data, 2)),
                            **{name: f'{word(data, index):040x}' for index, name in
                               enumerate(('bridge', 'target', 'actor', 'coordinator', 'owner'), 3)},
                            'input': dynamic(data, 8, 11).hex(), 'committed': bool(word(data, 9)),
                            'returned': dynamic(data, 10, 11).hex()}
            events.append((step, 'probe'))
    if events != [(step, kind) for step in range(1, count+1) for kind in ('before', 'probe', 'after')]:
        raise Blocked('book_guard_event_order_incomplete')
    outsider = {row['actor'] for row in probes.values() if row['outsider']}
    bridges = {row['bridge'] for row in probes.values()}
    targets = {row['target'] for row in probes.values()}
    observer = emitter.removeprefix('0x').lower()
    if (len(outsider) != count//2 or len(bridges) != count or len(targets) != count or bridges & targets
            or observer in bridges | targets | outsider or outsider & (bridges | targets)):
        raise Blocked('book_guard_identity_alias_or_reuse')
    differences, results = [], []
    for expected in frozen['probes']:
        step = expected['index']
        row = probes[step]
        start = len(differences)
        for name in ('method', 'outsider', 'input'):
            comparison(differences, step, name, row[name], expected[name])
        comparison(differences, step, 'coordinator', row['coordinator'], row['bridge'])
        comparison(differences, step, 'owner', row['owner'], observer)
        if expected['outsider']:
            if row['actor'] == observer:
                differences.append({'step': step, 'field': 'outsider_actor_is_owner'})
        else:
            comparison(differences, step, 'actor', row['actor'], observer)
        comparison(differences, step, 'before', states[step, 0], expected['before'])
        comparison(differences, step, 'after', states[step, 1], expected['before'])
        comparison(differences, step, 'committed', row['committed'], False)
        comparison(differences, step, 'returned', row['returned'], frozen['coordinator_rejection'])
        results.append({'index': step, 'book': expected['book'], 'method': expected['name'],
                        'outsider': expected['outsider'], 'committed': row['committed'],
                        'state_unchanged': states[step, 0] == states[step, 1],
                        'status': 'verified' if start == len(differences) else 'mismatch'})
    return {'schema': 1, 'status': 'verified' if not differences else 'mismatch', 'probes': count,
            'state_snapshots': len(states), 'financial_field_comparisons': count*58,
            'committed_direct_calls': sum(row['committed'] for row in probes.values()),
            'results': results, 'differences': differences,
            'raw_log_sha256': sha256(tool['stdout'].encode()).hexdigest(),
            'limits': ['Fixed receipt0/account0/amount17 and two callers across eleven mutators.',
                       'Fresh deployments and measured29-field projection; arbitrary storage and persistence are unqualified.',
                       'Recorder/source review establishes selected target identity; logs alone cannot attest to their own producer.']}
