"""Observe six token allowances separately from the accepted 23-field financial schema."""
from ethereum_hash import keccak
from foundation import Blocked
from advanced_financial_evidence import logs, word, comparison
import advanced_stableswap_evidence as financial

ALLOWANCES = '0x' + keccak(b'StableAllowances(uint256,bool,uint256[])').hex()
ROLLBACK = '0x' + keccak(b'AllowanceRollback(uint256[],uint256[],uint256[],uint256[],bool,bytes)').hex()


def vector(data, offset, count):
    if offset % 32 or offset < 6*32 or word(data, offset//32) != count or offset+32*(count+1) > len(data):
        raise Blocked('allowance_probe_vector')
    return [word(data, offset//32+i+1) for i in range(count)]


def inspect(tool, old, frozen, inputs):
    base = financial.inspect(tool, old, inputs)
    snapshots, probes, order, emitters = {}, [], [], set()
    financial_emitters = {row['address'] for row in logs(tool) if row['topics'] == [financial.STATE]}
    for row in logs(tool):
        if row['topics'] not in ([ALLOWANCES], [ROLLBACK]):
            continue
        emitters.add(row['address'])
        data = bytes.fromhex(row['data'].removeprefix('0x'))
        if row['topics'] == [ALLOWANCES]:
            step, phase = word(data, 0), word(data, 1)
            if len(data) != 10*32 or word(data, 2) != 96 or word(data, 3) != 6 or phase not in (0, 1) or (step, phase) in snapshots:
                raise Blocked('allowance_snapshot_shape')
            snapshots[step, phase] = [word(data, i) for i in range(4, 10)]
            order.append((step, phase))
        else:
            probes.append(data)
            order.append('probe')
    expected_order = [(r['step'], r['phase']) for r in frozen['allowances']] + ['probe']
    if order != expected_order or len(probes) != 1 or emitters != financial_emitters or len(emitters) != 1:
        raise Blocked('allowance_observation_order')
    differences = []
    for row in frozen['allowances']:
        comparison(differences, row['step'], 'allowance.' + str(row['phase']), snapshots[row['step'], row['phase']], row['values'])
    data, probe = probes[0], frozen['probe']
    # Canonical, non-overlapping ABI tails including the exact Error(string) bytes.
    sizes = (23, 23, 6, 6)
    offset = 6*32
    values = []
    for i, size in enumerate(sizes):
        if word(data, i) != offset:
            raise Blocked('allowance_probe_noncanonical')
        values.append(vector(data, offset, size))
        offset += 32*(size+1)
    if word(data, 5) != offset or word(data, 4) not in (0, 1):
        raise Blocked('allowance_probe_shape')
    length = word(data, offset//32)
    returned = data[offset+32:offset+32+length]
    end = offset+32+((length+31)//32)*32
    if len(data) != end or any(data[offset+32+length:]):
        raise Blocked('allowance_probe_tail')
    error = keccak(b'Error(string)')[:4] + (32).to_bytes(32, 'big') + (9).to_bytes(32, 'big') + b'allowance'.ljust(32, b'\0')
    rollback = []
    for field, actual, expected in zip(('beforeFinancial', 'afterFinancial', 'beforeAllowances', 'afterAllowances'), values,
            (probe['financial'], probe['financial'], probe['allowances'], probe['allowances']), strict=True):
        comparison(rollback, 20, field, actual, expected)
    comparison(rollback, 20, 'committed', bool(word(data, 4)), False)
    comparison(rollback, 20, 'rejection', returned.hex(), error.hex())
    return {'schema': 1, 'status': 'verified' if base['status'] == 'verified' and not differences and not rollback else 'mismatch',
        'financial_status': base['status'], 'allowance_status': 'verified' if not differences else 'mismatch',
        'rollback_status': 'verified' if not rollback else 'mismatch', 'financial': base,
        'allowance_comparisons': len(snapshots)*6, 'allowance_differences': differences, 'rollback_differences': rollback,
        'limits': ['Recorded ordinary token allowances and one second-pull rollback; arbitrary token callbacks remain unmeasured.',
                   'Exit-only source control and allowance source control have separate semantic verdicts.']}
