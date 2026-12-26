"""Build and run the finite explicit-token experiment in separate immutable jails."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding, reviewed
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
from solana_native_graph import verify_graph
import token_base_evidence as evidence

BASE = ROOT / 'research/advanced-program/solana/token-base-v4'
HOST_INPUTS = ('fixtures/advanced-token-base/harness.rs', 'fixtures/solana-native/Cargo.toml',
    'fixtures/solana-native/Cargo.lock', 'tools/locks/solana-native-linux.json', 'tools/build_token_base_host.sh')
RUN_INPUTS = ('tools/advanced_token_base.py', 'tools/token_base_worker.py', 'tools/run_token_base.sh')


def freeze():
    cases, expected = evidence.reference()
    put(BASE / 'cases.json', encoded(cases))
    value = {'schema': 1, 'cases': binding('research/advanced-program/solana/token-base-v4/cases.json'),
        'expected': expected, 'reference': binding('src/token_base_evidence.py'),
        'policy': binding('specifications/financial/advanced-token-candidate.md'),
        'abi_source': binding('research/advanced-program/solana/token-base-v4/sources.json'),
        'origin': 'Local lead handwritten lifecycle and error expectations, separate from external raw observer author.',
        'frozen_before_execution': True, 'candidate_only': True}
    put(BASE / 'freeze.json', encoded(value))
    return {'transactions': len(expected), 'frozen': binding('research/advanced-program/solana/token-base-v4/freeze.json')}


def extract():
    _, response, review = reviewed('adv-token-base-observer-loader-v4b', accepted=False)
    files = response['files']
    if (len(files) != 1 or files[0]['path'] != 'fixtures/advanced-token-base/harness.rs'
            or len(files[0]['content'].encode()) > 32768 or response.get('missing')):
        raise Blocked('token_observer_proposal_scope_or_missing')
    put(ROOT / files[0]['path'], files[0]['content'].encode())
    put(BASE / 'observer-provenance.json', encoded({'schema': 1, 'review': review,
        'source': binding(files[0]['path']), 'status': 'independent_proposal_extracted_not_executed'}))
    return {'observer': binding(files[0]['path'])}


def stage_host(jail):
    for name in ('Cargo.toml', 'Cargo.lock'):
        (jail / 'app' / name).write_bytes((ROOT / 'fixtures/solana-native' / name).read_bytes())
    (jail / 'app/src/main.rs').write_bytes((ROOT / 'fixtures/advanced-token-base/harness.rs').read_bytes())
    (jail / 'graph.json').write_bytes((ROOT / 'tools/locks/solana-native-linux.json').read_bytes())


def publish_host(path):
    raw = path.read_bytes()
    if raw[:6] != b'\x7fELF\x02\x01' or raw[18:20] != b'\x3e\x00':
        raise Blocked('token_observer_elf_required')
    inputs = {path: binding(path) for path in HOST_INPUTS}
    identity = sha256(encoded(inputs)).hexdigest()
    directory = ROOT / 'runs/advanced-token-base-host' / identity
    put(directory / 'observer', raw)
    value = {'schema': 1, 'inputs': inputs, 'binary': binding((directory / 'observer').relative_to(ROOT).as_posix()),
        'status': 'built', 'dependency_graph': binding('tools/locks/solana-native-linux.json')}
    put(directory / 'build.json', encoded(value))
    put(BASE / 'host.json', encoded({'build': binding((directory / 'build.json').relative_to(ROOT).as_posix())}))
    return {'observer_bytes': len(raw), 'build': (directory / 'build.json').relative_to(ROOT).as_posix()}


def prepare():
    marker = json.loads((BASE / 'host.json').read_bytes())
    host = json.loads((ROOT / marker['build']['path']).read_bytes())
    for path, pin in host['inputs'].items():
        if binding(path) != pin:
            raise Blocked('token_observer_host_input_changed')
    value = {'schema': 1, 'authorization': 'Owned synthetic candidate characterization, no compatibility promotion.',
        'host_build': marker['build'], 'bindings': {'observer': host['binary'],
            'program': binding('research/advanced-program/solana/token-candidates/spl_token-3.5.0.so'),
            'cases': binding('research/advanced-program/solana/token-base-v4/cases.json')},
        'frozen': binding('research/advanced-program/solana/token-base-v4/freeze.json'),
        'reference': binding('src/token_base_evidence.py'), 'inputs': {path: binding(path) for path in RUN_INPUTS},
        'program_id': evidence.PROGRAM, 'program_base58': evidence.PROGRAM_TEXT,
        'loader': 'BPFLoader2111111111111111111111111111111111',
        'support_status': 'candidate_experiment_only_source_build_and_binary_notices_unresolved'}
    put(BASE / 'approval.json', encoded(value))
    return {'approval_sha256': sha256(encoded(value)).hexdigest()}


def approval(pin=None):
    raw = (BASE / 'approval.json').read_bytes()
    if pin is not None and sha256(raw).hexdigest() != pin:
        raise Blocked('token_approval_changed')
    value = json.loads(raw)
    for reference in (*value['bindings'].values(), *value['inputs'].values(), value['host_build'], value['frozen'], value['reference']):
        if binding(reference['path']) != reference:
            raise Blocked('token_approved_input_changed')
    return value, sha256(raw).hexdigest()


def stage(jail, pin):
    value, _ = approval(pin)
    for key, target in (('observer', 'bin/observer'), ('program', 'program.so'), ('cases', 'cases.json')):
        (jail / target).write_bytes((ROOT / value['bindings'][key]['path']).read_bytes())
        (jail / target).chmod(0o555 if key == 'observer' else 0o444)
    (jail / 'binding.json').write_bytes(encoded(value))
    (jail / 'binding.json').chmod(0o444)


def execute():
    value, pin = approval()
    directory = ROOT / 'runs/advanced-token-base' / uuid4().hex
    put(directory / 'request.json', encoded({'approval': value, 'approval_sha256': pin}))
    linux = '/mnt/' + ROOT.as_posix()[0].lower() + ROOT.as_posix()[2:]
    result = subprocess.run(['wsl.exe', '-d', 'Ubuntu-24.04', '-u', 'root', '--', '/bin/bash',
        linux + '/tools/run_token_base.sh', pin], capture_output=True, timeout=90)
    put(directory / 'stdout.json', result.stdout)
    put(directory / 'stderr.log', result.stderr)
    grade = {'schema': 1, 'status': 'incomplete', 'exit_code': result.returncode,
        'receipt': directory.relative_to(ROOT).as_posix()}
    try:
        raw = json.loads(result.stdout)
        if (result.returncode != 0 or result.stderr or raw['status'] != 'observed' or raw['stderr']
                or raw['binding'] != value or not raw['containment'] or not all(v is True for v in raw['containment'].values())):
            raise Blocked('token_original_runtime_incomplete')
        frozen = json.loads((BASE / 'freeze.json').read_bytes())
        grade.update(evidence.grade(raw['stdout'], frozen['expected']))
    except (Blocked, ValueError, KeyError, TypeError) as error:
        grade['reason'] = str(error)
    put(directory / 'grade.json', encoded(grade))
    put(BASE / 'latest.json', encoded({'grade': binding((directory / 'grade.json').relative_to(ROOT).as_posix()),
        'stdout': binding((directory / 'stdout.json').relative_to(ROOT).as_posix())}))
    return {key: value for key, value in grade.items() if key != 'differences'} | {'differences': len(grade.get('differences', []))}


if __name__ == '__main__':
    action, *arguments = sys.argv[1:]
    if action == 'stage-host':
        stage_host(Path(arguments[0]))
    elif action == 'verify-host':
        verify_graph(json.loads(Path(arguments[0]).read_bytes()), json.load(sys.stdin))
    elif action == 'stage':
        stage(Path(arguments[0]), arguments[1])
    else:
        actions = {'freeze': freeze, 'extract': extract, 'prepare': prepare,
            'publish-host': lambda: publish_host(Path(arguments[0])), '--execute-approved': execute}
        print(json.dumps(actions[action]()))
