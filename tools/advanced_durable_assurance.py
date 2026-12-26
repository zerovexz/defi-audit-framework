"""Handwritten independent expectations and original cross-process crash observations."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
from advanced_acceptances import binding

BASE = ROOT / 'research/advanced-program/bridge/durable'
INPUTS = ('src/durable_settlement.py', 'tools/durable_settlement_worker.py',
          'tools/run_durable_settlement.sh', 'tools/advanced_durable_assurance.py')


def freeze():
    state = {'wallets': [100, 100], 'escrow': 0, 'active': [0, 0], 'released': [0, 0],
             'receipts': {}, 'clock': 0, 'paused': False}
    initial = deepcopy(state)
    steps, expected, journal = [], [], 0

    def add(label, op, accepted, updates=None, crash=None, retry=False, caller='owner', request_id=None, duplicate=False):
        nonlocal journal
        before = deepcopy(state)
        if updates:
            updates()
        request = {'request_id': request_id or label, 'caller': caller, 'operation': op}
        steps.append({'id': label, 'request': request, 'crash_at': crash, 'retry': retry})
        if not duplicate:
            journal += 1
        expected.append({'id': label, 'accepted': accepted, 'before': before, 'after': deepcopy(state),
            'recovered': before if crash == 'before-commit' else deepcopy(state), 'journal_entries': journal,
            'recovered_journal_entries': journal-1 if crash == 'before-commit' else journal,
            'crash_at': crash, 'retry': retry})

    def lock(ident, user, amount):
        state['wallets'][user] -= amount
        state['escrow'] += amount
        state['receipts'][ident] = {'account': user, 'amount': amount, 'created': state['clock'], 'canonical': False, 'status': 'locked'}

    r0 = {'kind': 'lock', 'id': 'receipt0', 'account': 0, 'amount': 30, 'domain': 'local-v1'}
    r1 = {'kind': 'lock', 'id': 'receipt1', 'account': 1, 'amount': 41, 'domain': 'local-v1'}
    add('lock-before', r0, True, lambda: lock('receipt0', 0, 30), 'before-commit', True)
    add('lock-duplicate', r0, True, request_id='lock-before', duplicate=True)
    add('request-conflict', dict(r0, amount=31), False, request_id='lock-before', duplicate=True)
    add('unauthorized', r1, False, caller='outsider')
    add('lock-after', r1, True, lambda: lock('receipt1', 1, 41), 'after-commit', True)
    add('no-canonical', {'kind': 'activate', 'id': 'receipt0'}, False)
    add('attest', {'kind': 'attest', 'id': 'receipt0', 'canonical': True}, True,
        lambda: state['receipts']['receipt0'].update(canonical=True), 'before-commit', True)
    add('advance-one', {'kind': 'advance', 'ticks': 1}, True, lambda: state.update(clock=1))
    add('too-early', {'kind': 'activate', 'id': 'receipt0'}, False)
    add('advance-two', {'kind': 'advance', 'ticks': 1}, True, lambda: state.update(clock=2))

    def activate():
        state['active'][0] = 30
        state['receipts']['receipt0']['status'] = 'active'
    add('activate', {'kind': 'activate', 'id': 'receipt0'}, True, activate, 'after-commit', True)
    add('pause', {'kind': 'pause', 'value': True}, True, lambda: state.update(paused=True))
    add('paused-lock', dict(r0, id='receipt2'), False)

    def refund():
        state['wallets'][1] = 100
        state['escrow'] = 30
        state['receipts']['receipt1']['status'] = 'refunded'
    add('refund', {'kind': 'refund', 'id': 'receipt1'}, True, refund, 'before-commit', True)

    def redeem():
        state['active'][0] = 0
        state['escrow'] = 0
        state['released'][0] = 30
        state['receipts']['receipt0']['status'] = 'redeemed'
    add('redeem', {'kind': 'redeem', 'id': 'receipt0'}, True, redeem, 'after-commit', True)
    add('redeem-twice', {'kind': 'redeem', 'id': 'receipt0'}, False)
    add('attest-settled', {'kind': 'attest', 'id': 'receipt0', 'canonical': False}, False)
    add('unpause', {'kind': 'pause', 'value': False}, True, lambda: state.update(paused=False))
    add('receipt-duplicate', r0, False)
    for label, op in (('bad-amount', dict(r1, id='unused', amount=True)),
                      ('bad-account', dict(r1, id='unused', account=False)),
                      ('bad-domain', dict(r1, id='unused', domain='elsewhere')),
                      ('unknown-kind', {'kind': 'restore'}), ('extra-field', dict(r1, unused=1)),
                      ('bad-clock', {'kind': 'advance', 'ticks': True}),
                      ('bad-pause', {'kind': 'pause', 'value': 1})):
        add(label, op, False)
    inputs = {'schema': 1, 'steps': steps}
    frozen = {'schema': 1, 'initial': initial, 'steps': expected, 'cases': binding_path('cases.json', inputs),
        'policy': binding('specifications/financial/advanced-durable-settlement.md'),
        'origin': 'Handwritten local-lead expectations from policy, not implementation replay or observed output.',
        'independent_implementation_author': 'Completed omni2 adv-durable-settlement-implementation, policy-only packet.',
        'frozen_before_execution': True}
    put(BASE / 'freeze.json', encoded(frozen))
    approval = {'schema': 1, 'inputs': {path: binding(path) for path in INPUTS}, 'cases': frozen['cases'],
        'policy': frozen['policy'], 'authorization': 'Owned local educational code in isolated network-disabled WSL jail.'}
    put(BASE / 'approval.json', encoded(approval))
    return {'steps': len(steps), 'crashes': sum(bool(s['crash_at']) for s in steps), 'approval': sha256(encoded(approval)).hexdigest()}


def binding_path(name, value):
    put(BASE / name, encoded(value))
    return binding((BASE / name).relative_to(ROOT).as_posix())


def approval(pin=None):
    raw = (BASE / 'approval.json').read_bytes()
    if pin and sha256(raw).hexdigest() != pin:
        raise Blocked('durable_approval_changed')
    row = json.loads(raw)
    for item in [*row['inputs'].values(), row['cases'], row['policy']]:
        if binding(item['path']) != item:
            raise Blocked('durable_approved_input_changed')
    return row, sha256(raw).hexdigest()


def stage(jail, pin):
    row, _ = approval(pin)
    for item, target in ((row['inputs']['src/durable_settlement.py'], 'app/durable_settlement.py'), (row['cases'], 'cases.json')):
        (jail / target).write_bytes((ROOT / item['path']).read_bytes())
        (jail / target).chmod(0o444)
    (jail / 'binding.json').write_bytes(encoded(row))
    (jail / 'binding.json').chmod(0o444)


def value(process):
    if process['exit_code'] != 0 or process['stderr']:
        raise Blocked('durable_child_incomplete')
    return json.loads(process['stdout'])


def grade(observation, approved):
    frozen = json.loads((BASE / 'freeze.json').read_bytes())
    if observation['status'] != 'observed' or observation['binding'] != approved or not observation['containment'] or not all(v is True for v in observation['containment'].values()):
        raise Blocked('durable_containment_or_binding')
    differences, comparisons = [], 0
    def compare(label, actual, expected):
        nonlocal comparisons
        comparisons += 1
        if encoded(actual) != encoded(expected):
            differences.append({'field': label, 'actual': actual, 'expected': expected})
    compare('initial', value(observation['initial'])['state'], frozen['initial'])
    if len(observation['observations']) != len(frozen['steps']):
        raise Blocked('durable_step_set')
    for row, expected in zip(observation['observations'], frozen['steps'], strict=True):
        if row['id'] != expected['id']:
            raise Blocked('durable_step_identity')
        prefix = row['id'] + '.'
        compare(prefix+'before', value(row['before'])['state'], expected['before'])
        if expected['crash_at']:
            compare(prefix+'crash', row['first']['exit_code'], 71 if expected['crash_at'] == 'before-commit' else 72)
            compare(prefix+'no-output', [row['first']['stdout'], row['first']['stderr']], ['', ''])
        else:
            compare(prefix+'accepted', value(row['first'])['accepted'], expected['accepted'])
        for field in ('recovered', 'after'):
            actual = value(row[field])
            compare(prefix+field+'.state', actual['state'], expected[field] if field == 'recovered' else expected['after'])
            compare(prefix+field+'.journal', actual['journal_entries'], expected['recovered_journal_entries'] if field == 'recovered' else expected['journal_entries'])
            compare(prefix+field+'.audit', actual['audit_valid'], True)
        if expected['retry']:
            compare(prefix+'retry-accepted', value(row['retry'])['accepted'], expected['accepted'])
    return {'schema': 1, 'status': 'verified' if not differences else 'mismatch', 'transitions': len(frozen['steps']),
        'comparisons': comparisons, 'crash_boundaries': sum(bool(s['crash_at']) for s in frozen['steps']), 'differences': differences,
        'limits': ['Same-machine process crash and SQLite restart, not filesystem power loss or distributed finality.',
                   'Independent Python implementation, not persistence of the earlier EVM state.',
                   'Journal hashes detect inconsistent edits; they are not authentication against complete database replacement.']}


def execute():
    approved, pin = approval()
    directory = ROOT / 'runs/advanced-durable' / uuid4().hex
    put(directory / 'request.json', encoded({'approval': approved, 'approval_sha256': pin}))
    linux = '/mnt/' + ROOT.as_posix()[0].lower() + ROOT.as_posix()[2:]
    command = ['wsl.exe', '-d', 'Ubuntu-24.04', '-u', 'root', '--', '/bin/bash', linux+'/tools/run_durable_settlement.sh', pin]
    proc = subprocess.run(command, capture_output=True, timeout=80)
    put(directory / 'stdout.json', proc.stdout)
    put(directory / 'stderr.log', proc.stderr)
    result = {'status': 'incomplete', 'exit_code': proc.returncode, 'receipt': directory.relative_to(ROOT).as_posix()}
    try:
        if proc.returncode or proc.stderr:
            raise Blocked('durable_runtime_failed')
        result.update(grade(json.loads(proc.stdout), approved))
    except (Blocked, ValueError, KeyError, TypeError) as error:
        result['reason'] = str(error)
    put(directory / 'grade.json', encoded(result))
    put(BASE / 'latest.json', encoded({'grade': binding((directory / 'grade.json').relative_to(ROOT).as_posix()),
        'stdout': binding((directory / 'stdout.json').relative_to(ROOT).as_posix())}))
    return result


if __name__ == '__main__':
    if sys.argv[1:] == ['freeze']:
        print(json.dumps(freeze()))
    elif sys.argv[1:] == ['--execute-approved']:
        print(json.dumps(execute()))
    elif sys.argv[1] == 'stage':
        stage(Path(sys.argv[2]), sys.argv[3])
    else:
        raise Blocked('durable_action')
