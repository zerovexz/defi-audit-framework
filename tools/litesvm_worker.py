"""Capture the fixed System Program experiment in the isolated local runtime."""
from hashlib import sha256
from pathlib import Path

from amm_worker import measured


PROGRAM = Path('/bin/litesvm-system-transfer')
PIN = '5b6fa35a8e43c85faa7b75e124e9064bec2dd9f23a2d9ab1ccd6fde14c51e0c6'


def capture(text):
    if len(text) > 8192 or not text.isascii():
        raise ValueError
    observed = {}
    for line in text.splitlines():
        kind, case, *fields = line.split()
        if case not in ('success', 'rollback'):
            raise ValueError
        if kind == 'account':
            phase, role, key, amount, owner = fields
            tag = (case, phase, role)
            value = {'address': key, 'lamports': int(amount), 'owner': owner}
        elif kind == 'result':
            phase, status, fee, index, code = fields
            tag = (case, phase)
            value = {'outcome': status, 'fee': int(fee), 'index': index, 'code': code}
        elif kind == 'unchanged' and fields == ['true']:
            tag, value = (case, kind), True
        else:
            raise ValueError
        if tag in observed:
            raise ValueError
        observed[tag] = value
    roles = ('payer', 'recipient', 'third')
    previous = None
    checks = []
    for case in ('success', 'rollback'):
        before, simulated, after = ([observed.pop((case, phase, role)) for role in roles]
                                     for phase in ('before', 'after_simulation', 'after_send'))
        preview = observed.pop((case, 'simulate'))
        commit = observed.pop((case, 'send'))
        keys = [item['address'] for item in before]
        if (not observed.pop((case, 'unchanged')) or simulated != before or len(set(keys)) != 3
                or (previous is not None and previous != before) or preview != commit or commit['fee'] <= 0
                or keys != [item['address'] for item in after]
                or any(item['owner'] != '1' * 32 for item in before + after)):
            raise ValueError
        if case == 'success':
            if (preview['outcome'], preview['index'], preview['code']) != ('ok', '-', '-'):
                raise ValueError
            if [observed.pop((case, 'simulated', role)) for role in roles[:2]] != after[:2]:
                raise ValueError
            expected = [-17 - commit['fee'], 17, 0]
        else:
            if (preview['outcome'], preview['index'], preview['code']) != ('custom', '1', '1'):
                raise ValueError
            expected = [-commit['fee'], 0, 0]
        deltas = [b['lamports'] - a['lamports'] for a, b in zip(before, after)]
        if deltas != expected:
            raise ValueError
        checks.append({'property': 'P28-SYSTEM-TRANSFER', 'control': case, 'before': before,
                       'after': after, 'result': commit, 'deltas': deltas, 'simulation_unchanged': True})
        previous = after
    if observed:
        raise ValueError
    return checks


def execute(invoke):
    if not PROGRAM.is_file() or sha256(PROGRAM.read_bytes()).hexdigest() != PIN:
        return {'tool': 'litesvm', 'status': 'unavailable', 'code': 'optional_runtime_missing'}
    row = measured(invoke, 'litesvm', (str(PROGRAM),), 5)
    row.update(version='0.15.2', source={'binary_sha256': PIN, 'system_program': '4.1.2'})
    if row['status'] == 'completed':
        try:
            if row['exit_code'] != 0 or row['stderr']:
                raise ValueError
            row.update(checks=capture(row['stdout']), code='system_transfer_observed')
        except (KeyError, ValueError, TypeError):
            row.update(status='failed', code='system_transfer_mismatch')
    return row
