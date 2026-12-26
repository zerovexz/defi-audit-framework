"""Grade the pinned arithmetic Mutmut pilot from independent labels and queue artifacts."""
import hashlib
import json
from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields

LABEL = 'tests/labels/astra-mutmut-assurance.json'
PIN = '48d6e8221e5dd20a4ea7fab7fcb4e0de86f82339ebff93bdc117ed238a803e6d'
RUNS = {
    'b6e1f96be5ed4eefbe34da0515bfee85': ('astra-mutmut-r4', 'd9543965404f2cb97dc418ea7544f6a4ebda0d2e35fff67c86dbe2a05ae3c2e8'),
    '4447822cd37c419c8d7a2100b7ce3af1': ('astra-mutmut-r4', '0425b6212abd415364c9500dc106d0c0d0dbd492a2fef6956bf76a84d5d9a99e'),
    'b70068a4e4d648b99b996b4d5746653d': ('astra-mutmut-r5', '2da042ea006ea81cf42aec354fced14dba21f6bbd29b8a6aa3cfcc57f7a41174'),
}
OUTCOMES = ('killed', 'survived', 'error', 'timeout', 'untested')
CONTAINMENT = {'egress_denied', 'host_paths_hidden', 'immutable_input', 'limits',
               'no_inherited_environment', 'scratch_writable', 'unprivileged_pid_namespace'}
NATIVE = ['coverage/tracer.cpython-312-x86_64-linux-gnu.so', 'libcst/native.cpython-312-x86_64-linux-gnu.so',
          'yaml/_yaml.cpython-312-x86_64-linux-gnu.so', 'setproctitle/_setproctitle.cpython-312-x86_64-linux-gnu.so']


def _exact(left, right):
    return json.dumps(left, sort_keys=True, separators=(',', ':')) == json.dumps(
        right, sort_keys=True, separators=(',', ':'))


def grade(root, reports):
    raw = bounded_read(local_path(root, LABEL), 8192)
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise Blocked('mutmut_labels_changed')
    labels = json.loads(raw, object_pairs_hook=unique_fields)
    if labels.get('schema') != 1 or set(reports) != set(RUNS):
        raise Blocked('mutmut_run_set_changed')
    results = {}
    if any(set(labels[suite]) != {'debit', 'credit'} for suite in ('weak', 'strong')):
        raise Blocked('mutmut_labels_invalid')
    for job, (project, digest) in RUNS.items():
        report = reports[job]
        scope = report.get('scope', {})
        if (report.get('id') != job or report.get('evidence_hash') != digest
                or report.get('artifact_verified') is not True or report.get('status') != 'completed'
                or scope.get('project') != project or scope.get('type') != 'model_suite'
                or scope.get('authorization') != 'project_owned_pinned_model_suite'
                or scope.get('environment') != 'isolated-local-wsl' or scope.get('modules') != ['E']
                or scope.get('network') is not False or scope.get('engines') != ['mutmut']
                or scope.get('verification_input_sha256') != {
                    'fixtures/test-assurance/arithmetic.py': labels['source_sha256']['original'],
                    'fixtures/test-assurance/arithmetic_suite.py': labels['suite_sha256']}):
            raise Blocked('mutmut_scope_or_artifact_mismatch')
        observation = report['artifact']['observation']
        controls = observation.get('containment')
        if type(controls) is not dict or controls.keys() != CONTAINMENT or not all(v is True for v in controls.values()):
            raise Blocked('mutmut_containment_unverified')
        rows = [row for row in observation['tools'] if row.get('tool') == 'mutmut' and row.get('status') == 'completed']
        if len(rows) != 1:
            raise Blocked('mutmut_measurement_unavailable')
        tool, = rows
        sources = tool['source']
        if (tool.get('version') != '3.10.0' or sources.get('runtime_sha256') != labels['runtime_sha256']
                or sources.get('sources') != labels['source_sha256'] or sources.get('distributions') != 19
                or sources.get('native') != NATIVE):
            raise Blocked('mutmut_runtime_or_source_mismatch')
        if len(tool.get('baseline', [])) != 2 or len(tool.get('checks', [])) != 4:
            raise Blocked('mutmut_observation_count_mismatch')
        actual = {}
        for suite in ('weak', 'strong'):
            baseline = [row for row in tool['baseline'] if row.get('suite') == suite]
            if len(baseline) != 1 or baseline[0].get('outcome') != 'clean':
                raise Blocked('mutmut_baseline_failed')
            baseline_run = baseline[0]['observed']
            expected_calls = labels['baseline_returns'][suite]
            if (baseline[0].get('case') != 'original' or baseline_run.get('case') != 'original'
                    or baseline_run.get('suite') != suite
                    or baseline_run.get('pytest_exit') != 0
                    or baseline_run.get('module_origin') != f'/scratch/original/arithmetic.py'
                    or baseline_run.get('module_sha256') != labels['source_sha256']['original']
                    or baseline_run.get('function_files') != {
                        'debit': '/scratch/original/arithmetic.py', 'credit': '/scratch/original/arithmetic.py'}
                    or not _exact(baseline_run.get('calls'), expected_calls)
                    or [item[0] for item in baseline_run.get('reports', [])] != labels['baseline'][suite]
                    or any(item[1:] != ['pass'] for item in baseline_run['reports'])):
                raise Blocked('mutmut_baseline_observation_mismatch')
            actual[suite] = {}
            for case, label in labels[suite].items():
                rows = [item for item in tool['checks'] if item.get('suite') == suite and item.get('case') == case]
                if len(rows) != 1:
                    raise Blocked('mutmut_observation_count_mismatch')
                row, = rows
                observed = row.get('observed')
                calls = observed.get('calls') if isinstance(observed, dict) else None
                reports_seen = observed.get('reports') if isinstance(observed, dict) else None
                if (type(observed) is not dict or type(calls) is not list or type(reports_seen) is not list
                        or row.get('outcome') != label['outcome'] or observed.get('case') != case or observed.get('suite') != suite
                        or not _exact(observed.get('pytest_exit'), label['exit'])
                        or observed.get('module_origin') != f'/scratch/{case}/arithmetic.py'
                        or observed.get('module_sha256') != labels['source_sha256'][case]
                        or observed.get('function_files') != {'debit': f'/scratch/{case}/arithmetic.py',
                                                            'credit': f'/scratch/{case}/arithmetic.py'}
                        or not _exact(calls, label['returns'])
                        or reports_seen != label['reports']
                        or any(type(call) is not list or len(call) != 3 or type(call[2]) is not int for call in calls)):
                    raise Blocked('mutmut_labeled_outcome_mismatch')
                actual[suite][case] = row['outcome']
        counts = {suite: {outcome: list(cases.values()).count(outcome) for outcome in OUTCOMES}
                  for suite, cases in actual.items()}
        if not _exact(tool.get('outcomes'), counts):
            raise Blocked('mutmut_totals_mismatch')
        results[job] = actual
    totals = {}
    for suite, rows in labels.items():
        if suite not in ('weak', 'strong'):
            continue
        killed = sum(value['outcome'] == 'killed' for value in rows.values())
        survived = sum(value['outcome'] == 'survived' for value in rows.values())
        totals[suite] = {'killed': killed, 'survived': survived, 'score': f'{killed}/{killed + survived}'}
    return {'status': 'verified', 'jobs': results, **totals}
