"""Loaded SBF caller/callee qualification with separate compiler, observer and policy pins."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
from solana_native_graph import verify_graph
from solana_native_evidence import public_key

BASE = ROOT / 'research/advanced-program/solana/cpi'
HOST_INPUTS = ('fixtures/advanced-sbf-cpi/harness.rs', 'fixtures/solana-native/Cargo.toml', 'fixtures/solana-native/Cargo.lock',
               'tools/locks/solana-native-linux.json', 'tools/build_sbf_cpi_host.sh')
RUN_INPUTS = ('tools/advanced_sbf_cpi.py', 'tools/sbf_cpi_worker.py', 'tools/run_sbf_cpi.sh')


def pda():
    prime = 2**255-19
    d = -121665 * pow(121666, prime-2, prime) % prime
    def on_curve(raw):
        y = int.from_bytes(raw, 'little') & (2**255-1)
        if y >= prime:
            return False
        y2 = y*y % prime
        square = (y2-1) * pow(d*y2+1, prime-2, prime) % prime
        return square == 0 or pow(square, (prime-1)//2, prime) == 1
    for bump in range(255, -1, -1):
        address = sha256(b'vault' + bytes([bump]) + bytes([43])*32 + b'ProgramDerivedAddress').digest()
        if not on_curve(address):
            return address.hex(), bump
    raise Blocked('cpi_pda_derivation')


def freeze():
    cases = []
    def add(ident, call_mode=1, mode='normal', amounts=None, balances=None, code=None, kind='custom', recovery=False, index=0):
        cases.append({'id': ident, 'call_mode': call_mode, 'mode': mode, 'amounts': amounts or [17],
            'balances': balances or [100, 7], 'recovery': recovery,
            '_expected': {'accepted': code is None and kind == 'custom', 'code': code, 'kind': kind, 'index': index}})
    add('forward')
    add('two-inner', amounts=[10, 20])
    add('pda-signed', call_mode=5)
    add('missing-signer', mode='missing-signer', code=3, recovery=True)
    add('signer-boundary', call_mode=3, mode='escalate-signer', code=None, kind='PrivilegeEscalation', recovery=True)
    add('readonly-forward', mode='readonly', code=4, recovery=True)
    add('writable-boundary', call_mode=2, mode='escalate-writable', code=None, kind='PrivilegeEscalation', recovery=True)
    add('outer-rollback', call_mode=4, code=44, recovery=True)
    add('wrong-pda', call_mode=5, mode='wrong-pda', code=14)
    for mode, code in (('wrong-owner', 6), ('wrong-authority', 8), ('wrong-type', 7), ('alias', 5),
                       ('missing-account', 1), ('extra-account', 1), ('bad-framing', 2), ('wrong-callee', 12)):
        add(mode, mode=mode, code=code, recovery=mode in ('missing-account', 'extra-account', 'bad-framing', 'wrong-callee', 'alias'))
    add('unknown-mode', call_mode=9, code=2, recovery=True)
    add('insufficient', amounts=[101], code=10, recovery=True)
    add('overflow', amounts=[1], balances=[100, 2**64-1], code=11)
    add('zero', amounts=[0], code=9, recovery=True)
    add('inner-second-fails', amounts=[10, 1000], code=10, index=1, recovery=True)
    expectations = []
    for case in cases:
        policy = case.pop('_expected')
        expectations.append(expected(case, policy))
    put(BASE / 'cases.json', encoded({'schema': 1, 'cases': cases}))
    frozen = {'schema': 1, 'expected': expectations, 'cases': binding((BASE / 'cases.json').relative_to(ROOT).as_posix()),
        'policy': binding('specifications/financial/advanced-solana-cpi.md'),
        'reference_author': 'Local lead, independently of external SBF caller author; no caller output used.',
        'pda_method': 'SHA256 domain/seeds and independently computed Edwards25519 decompression predicate.',
        'frozen_before_execution': True, 'limits': ['Finite local CPI/PDA boundary domain; no Anchor or token-program qualification.']}
    put(BASE / 'freeze.json', encoded(frozen))
    return {'cases': len(cases), 'same_vm_recoveries': sum(c['recovery'] for c in cases), 'pda': pda()}


def expected(case, policy):
    address, bump = pda()
    mode = case['mode']
    authority = address if case['call_mode'] == 5 and mode != 'wrong-pda' else public_key(11)
    keys = [public_key(7), authority, public_key(12), (bytes([21])*32).hex(), (bytes([22])*32).hex()]
    before = [{'address': key, 'owner': '00'*32, 'lamports': 10**9, 'executable': False, 'data': ''} for key in keys[:3]]
    for i, key in enumerate(keys[3:]):
        auth = public_key(12) if mode == 'wrong-authority' else authority
        data = bytearray(b'LEDGER01'+bytes.fromhex(auth)+case['balances'][i].to_bytes(8, 'little'))
        if mode == 'wrong-type' and i == 0:
            data[0] = 0
        before.append({'address': key, 'owner': (bytes([99 if mode == 'wrong-owner' and i == 0 else 42])*32).hex(),
                       'lamports': 10**9, 'executable': False, 'data': data.hex()})
    fee = 5000 if case['call_mode'] == 5 or mode in ('missing-signer', 'escalate-signer') else 10000
    after = deepcopy(before)
    after[0]['lamports'] -= fee
    if policy['accepted']:
        total = sum(case['amounts'])
        for i, balance in enumerate((case['balances'][0]-total, case['balances'][1]+total)):
            after[3+i]['data'] = before[3+i]['data'][:80] + balance.to_bytes(8, 'little').hex()
    result = {'status': 'committed' if policy['accepted'] else 'rejected', 'fee': fee}
    if not policy['accepted']:
        result.update(code=policy['code'], kind=policy['kind'], index=policy['index'])
    recovery = None
    if case['recovery']:
        recovered = deepcopy(after)
        recovered[0]['lamports'] -= 10000
        for i, balance in enumerate((case['balances'][0]-1, case['balances'][1]+1)):
            recovered[3+i]['data'] = before[3+i]['data'][:80] + balance.to_bytes(8, 'little').hex()
        recovery = {'result': {'status': 'committed', 'fee': 10000}, 'after': recovered}
    return {'id': case['id'], 'caller': (bytes([43])*32).hex(), 'callee': (bytes([42])*32).hex(),
        'pda': address, 'bump': bump, 'before': before, 'after_simulation': before, 'after': after,
        'simulation': result, 'result': result, 'recovery': recovery}


def stage_host(jail):
    for name in ('Cargo.toml', 'Cargo.lock'):
        (jail / 'app' / name).write_bytes((ROOT / 'fixtures/solana-native' / name).read_bytes())
    (jail / 'app/src/main.rs').write_bytes((ROOT / 'fixtures/advanced-sbf-cpi/harness.rs').read_bytes())
    (jail / 'graph.json').write_bytes((ROOT / 'tools/locks/solana-native-linux.json').read_bytes())


def publish_host(path):
    raw = path.read_bytes()
    if raw[:6] != b'\x7fELF\x02\x01' or raw[18:20] != b'\x3e\x00':
        raise Blocked('cpi_host_binary')
    sources = {p: binding(p) for p in HOST_INPUTS}
    identity = sha256(encoded(sources)).hexdigest()
    directory = ROOT / 'runs/advanced-sbf-cpi-host' / identity
    put(directory / 'observer', raw)
    row = {'schema': 1, 'status': 'built', 'inputs': sources, 'binary': binding((directory / 'observer').relative_to(ROOT).as_posix()),
           'route': 'two-loaded-sbf-programs-litesvm', 'dependency_graph': binding('tools/locks/solana-native-linux.json')}
    put(directory / 'build.json', encoded(row))
    put(BASE / 'host.json', encoded({'build': binding((directory / 'build.json').relative_to(ROOT).as_posix())}))
    return {'build': (directory / 'build.json').relative_to(ROOT).as_posix(), 'bytes': len(raw)}


def prepare():
    host_marker = json.loads((BASE / 'host.json').read_bytes())
    host = json.loads((ROOT / host_marker['build']['path']).read_bytes())
    for p, item in host['inputs'].items():
        if binding(p) != item:
            raise Blocked('cpi_host_input_changed')
    source = 'assessments/advanced-sbf-cpi/src/lib.rs'
    source_pin = binding(source)['sha256']
    caller = f'runs/advanced-sbf-cpi-build/{source_pin}/caller.so'
    compiler = json.loads((ROOT / caller).with_name('stdout.json').read_bytes())
    if compiler['status'] != 'compiled' or compiler['source_sha256'] != source_pin or binding(caller)['sha256'] != compiler['elf_sha256']:
        raise Blocked('cpi_caller_build_binding')
    files = {'observer': host['binary'], 'caller': binding(caller),
        'callee': binding('runs/advanced-sbf-build/46710c86821f4ca7933e21acaf9ed965/program.so'),
        'cases': binding((BASE / 'cases.json').relative_to(ROOT).as_posix()), 'source': binding(source),
        'compiler': binding(str((ROOT / caller).with_name('stdout.json').relative_to(ROOT).as_posix()))}
    row = {'schema': 1, 'bindings': files, 'host_build': host_marker['build'],
        'inputs': {p: binding(p) for p in RUN_INPUTS}, 'frozen': binding((BASE / 'freeze.json').relative_to(ROOT).as_posix()),
        'authorization': 'Owned educational programs only, two loaded SBF ELFs in isolated network-disabled LiteSVM.'}
    put(BASE / 'approval.json', encoded(row))
    return {'approval_sha256': sha256(encoded(row)).hexdigest()}


def approval(pin=None):
    raw = (BASE / 'approval.json').read_bytes()
    if pin and sha256(raw).hexdigest() != pin:
        raise Blocked('cpi_approval_changed')
    row = json.loads(raw)
    for item in [*row['bindings'].values(), *row['inputs'].values(), row['host_build'], row['frozen']]:
        if binding(item['path']) != item:
            raise Blocked('cpi_approved_input_changed')
    return row, sha256(raw).hexdigest()


def stage(jail, pin):
    row, _ = approval(pin)
    for key, target in (('observer', 'bin/observer'), ('caller', 'program.so'), ('callee', 'callee.so'), ('cases', 'cases.json')):
        (jail / target).write_bytes((ROOT / row['bindings'][key]['path']).read_bytes())
        (jail / target).chmod(0o555 if key == 'observer' else 0o444)
    (jail / 'binding.json').write_bytes(encoded(row))
    (jail / 'binding.json').chmod(0o444)


def grade(text):
    frozen = json.loads((BASE / 'freeze.json').read_bytes())
    rows = [json.loads(line) for line in text.splitlines()]
    if [r['id'] for r in rows] != [r['id'] for r in frozen['expected']]:
        raise Blocked('cpi_case_identity')
    differences, units = [], []
    for row, target in zip(rows, frozen['expected'], strict=True):
        def compare(field, actual, wanted):
            if encoded(actual) != encoded(wanted):
                differences.append({'case': row['id'], 'field': field, 'observed': actual, 'expected': wanted})
        for field in ('id', 'caller', 'callee', 'pda', 'bump', 'before', 'after_simulation', 'after'):
            compare(field, row[field], target[field])
        for phase in ('simulation', 'result'):
            actual, wanted = row[phase], target[phase]
            for key, value in wanted.items():
                compare(phase+'.'+key, actual.get(key), value)
            compute = actual.get('compute_units')
            if type(compute) is not int or not 0 < compute <= 1_400_000:
                differences.append({'case': row['id'], 'field': phase+'.compute_units'})
            if wanted['status'] == 'committed' or row['id'] == 'outer-rollback':
                if not any('invoke [2]' in line for line in actual.get('logs', [])):
                    differences.append({'case': row['id'], 'field': phase+'.missing_inner_invocation'})
        compare('simulation_compute', row['simulation']['compute_units'], row['result']['compute_units'])
        units.append({'id': row['id'], 'simulation': row['simulation']['compute_units'], 'execution': row['result']['compute_units']})
        if target['simulation']['status'] == 'committed':
            actual = sorted(row['simulation']['post_accounts'], key=lambda a: a['address'])
            compare('simulation.post_accounts', actual, sorted([target['after'][i] for i in (0, 3, 4)], key=lambda a: a['address']))
        if target['recovery'] is None:
            compare('recovery', row['recovery'], None)
        else:
            compare('recovery.after', row['recovery']['after'], target['recovery']['after'])
            for key, value in target['recovery']['result'].items():
                compare('recovery.'+key, row['recovery']['result'].get(key), value)
            compute = row['recovery']['result'].get('compute_units')
            if type(compute) is not int or not 0 < compute <= 1_400_000:
                differences.append({'case': row['id'], 'field': 'recovery.compute_units'})
    return {'schema': 1, 'status': 'verified' if not differences else 'mismatch', 'cases': len(rows),
        'same_vm_recoveries': sum(r['recovery'] is not None for r in rows), 'differences': differences,
        'compute_observations': units, 'route': 'two-loaded-sbf-programs-litesvm',
        'limits': ['No Anchor, SPL/Token-2022, initialization/lifecycle or cluster equivalence claim.',
                   'Positive observed compute is bounded; exhaustion and restart of an SVM process remain separate.']}


def execute():
    row, pin = approval()
    directory = ROOT / 'runs/advanced-sbf-cpi' / uuid4().hex
    put(directory / 'request.json', encoded({'approval': row, 'approval_sha256': pin}))
    linux = '/mnt/' + ROOT.as_posix()[0].lower() + ROOT.as_posix()[2:]
    proc = subprocess.run(['wsl.exe', '-d', 'Ubuntu-24.04', '-u', 'root', '--', '/bin/bash', linux+'/tools/run_sbf_cpi.sh', pin],
                          capture_output=True, timeout=90)
    put(directory / 'stdout.json', proc.stdout)
    put(directory / 'stderr.log', proc.stderr)
    result = {'status': 'incomplete', 'exit_code': proc.returncode, 'receipt': directory.relative_to(ROOT).as_posix()}
    try:
        observation = json.loads(proc.stdout)
        if proc.returncode or proc.stderr or observation['status'] != 'observed' or observation['stderr'] or observation['binding'] != row or not all(v is True for v in observation['containment'].values()):
            raise Blocked('cpi_runtime_incomplete')
        result.update(grade(observation['stdout']))
    except (Blocked, ValueError, KeyError, TypeError) as error:
        result['reason'] = str(error)
    put(directory / 'grade.json', encoded(result))
    put(BASE / 'latest.json', encoded({'grade': binding((directory / 'grade.json').relative_to(ROOT).as_posix()),
        'stdout': binding((directory / 'stdout.json').relative_to(ROOT).as_posix())}))
    return result


if __name__ == '__main__':
    action, *args = sys.argv[1:]
    if action == 'stage-host':
        stage_host(Path(args[0]))
    elif action == 'verify-host':
        verify_graph(json.loads(Path(args[0]).read_bytes()), json.load(sys.stdin))
    elif action == 'stage':
        stage(Path(args[0]), args[1])
    else:
        actions = {'freeze': freeze, 'prepare': prepare, '--execute-approved': execute,
                   'publish-host': lambda: publish_host(Path(args[0]))}
        print(json.dumps(actions[action]()))
