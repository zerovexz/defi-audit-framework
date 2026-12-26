"""Grade the fixed System Program transcript outside the Rust and queue workers."""
from hashlib import sha256
import json

from foundation import Blocked
import model_scope


JOB = '42e23e4a89814f6fbc321b6201fc855b'
DIGEST = 'c3e908f3ac4e40d728ec3667b6ae26fa2d02eef3099992a6e10678736f945fb5'
REPEAT = '744619f077294e458437c3f43d48e8e2'
REPEAT_DIGEST = '9e9e987419d0d2a941c9fe420dec892707befbf35d10b7af0678d2e98f3aab12'
BINARY = '5b6fa35a8e43c85faa7b75e124e9064bec2dd9f23a2d9ab1ccd6fde14c51e0c6'
REQUIREMENT = 'solana-local-accounting'
LIMITATIONS = ('LiteSVM 0.15.2 and native System Program 4.1.2, three prefunded synthetic accounts, '
               'one transfer and a failed two-instruction transaction. No custom programs or cluster state.')
CONTAINMENT = {'egress_denied', 'host_paths_hidden', 'immutable_input', 'limits',
               'no_inherited_environment', 'scratch_writable', 'unprivileged_pid_namespace'}
ACCOUNTS = {
    'payer': 'GmaDrppBC7P5ARKV8g3djiwP89vz1jLK23V2GBjuAEGB',
    'recipient': 'YMN9Qj5jPNp7j14VPcML1B6xGgcPWVZUGLFU3Mnyfaf',
    'third': 'cGfHiC6Kgg3FpFZvgwGcswsCRtp4aBP2fzuXRQPizuN',
}
OWNER = '1' * 32
FEE = 5_000  # One signature with the fixture's default fee schedule.


def reference():
    balances = dict.fromkeys(ACCOUNTS, 1_000_000_000)
    records, checks = {}, []
    for case, instructions in [('success', [('recipient', 17)]),
                               ('rollback', [('third', 9), ('recipient', 2_000_000_000)])]:
        opening = balances.copy()
        balances['payer'] -= FEE
        pending = balances.copy()
        result = {'outcome': 'ok', 'fee': FEE, 'index': '-', 'code': '-'}
        for index, (recipient, amount) in enumerate(instructions):
            if amount > pending['payer']:
                result.update(outcome='custom', index=str(index), code='1')
                break
            pending['payer'] -= amount
            pending[recipient] += amount
        else:
            balances = pending
        phases = {'before': opening, 'after_simulation': opening, 'after_send': balances}
        if result['outcome'] == 'ok':
            phases['simulated'] = {role: pending[role] for role in ('payer', 'recipient')}
        for phase, state in phases.items():
            for role, amount in state.items():
                records[f'{case}-{phase}-{role}'] = f'account {case} {phase} {role} {ACCOUNTS[role]} {amount} {OWNER}'
        for phase in ('simulate', 'send'):
            records[f'{case}-{phase}'] = (f"result {case} {phase} {result['outcome']} {FEE} "
                                          f"{result['index']} {result['code']}")
        records[f'{case}-unchanged'] = f'unchanged {case} true'
        summary = {'property': 'P28-SYSTEM-TRANSFER', 'control': case, 'result': result,
                   'simulation_unchanged': True, 'deltas': [balances[k] - opening[k] for k in ACCOUNTS]}
        for phase, state in [('before', opening), ('after', balances)]:
            summary[phase] = [{'lamports': state[k], 'address': addr, 'owner': OWNER} for k, addr in ACCOUNTS.items()]
        checks.append(summary)
    return records, checks


def grade(root, report, job, digest, *, project='astra-system-transfer'):
    artifact = report['artifact']
    if (report['id'] != job or report['status'] != 'completed' or report['artifact_verified'] is not True
            or report['evidence_hash'] != digest or artifact['id'] != job or artifact['status'] != 'completed'
            or sha256(json.dumps(artifact, sort_keys=True).encode()).hexdigest() != digest):
        raise Blocked('litesvm_artifact_mismatch')
    expected_scope = model_scope.scope(root, project, ['P'], ['litesvm'])
    obs = artifact['observation']
    if (any(row['code'] != 'model_suite_verified' or row['status'] != 'completed'
            for row in (report, artifact, obs)) or obs['solver_disagreements'] != []
            or json.dumps(report['scope'], sort_keys=True) != json.dumps(expected_scope, sort_keys=True)
            or obs['model_selection'] != {'modules': ['P'], 'engines': ['litesvm']}
            or not isinstance(obs['containment'], dict) or obs['containment'].keys() != CONTAINMENT
            or not all(x is True for x in obs['containment'].values())):
        raise Blocked('litesvm_scope_mismatch')
    if ([row['tool'] for row in obs['tools']] != ['fraction-models', 'litesvm']
            or any(row['status'] != 'completed' for row in obs['tools'])):
        raise Blocked('litesvm_runtime_mismatch')
    tool = obs['tools'][1]
    if (tool['source'] != {'binary_sha256': BINARY, 'system_program': '4.1.2'}
            or tool['code'] != 'system_transfer_observed' or tool['version'] != '0.15.2'
            or type(tool['exit_code']) is not int or tool['exit_code'] != 0 or tool['stderr'] != ''):
        raise Blocked('litesvm_runtime_mismatch')
    records, checks = reference()
    # Match snapshots by the full account identity, preserving multiplicity even if order changes.
    text = tool['stdout']
    if (not isinstance(text, str) or len(text) > 8192 or not text.endswith('\n')
            or sorted(text[:-1].split('\n')) != sorted(records.values())
            or json.dumps(tool['checks'], sort_keys=True) != json.dumps(checks, sort_keys=True)):
        raise Blocked('litesvm_observation_mismatch')
    return {'status': 'verified', 'job': job, 'sha256': digest, 'requirement': REQUIREMENT,
            'transcript_sha256': sha256(text.encode('ascii')).hexdigest(),
            'checks': list(records), 'limitations': LIMITATIONS}


def published(root, read_job):
    first, second = read_job(JOB), read_job(REPEAT)
    result = grade(root, first, JOB, DIGEST)
    repeat = grade(root, second, REPEAT, REPEAT_DIGEST)
    if (first['artifact']['input_sha256'] != second['artifact']['input_sha256']
            or result['transcript_sha256'] != repeat['transcript_sha256']):
        raise Blocked('litesvm_repeat_mismatch')
    return dict(result, repeat={'job': REPEAT, 'sha256': REPEAT_DIGEST})
