"""Bounded Mutmut API generation with separate clean and mutated pytest checks."""
import json
from pathlib import Path

from amm_worker import measured


def classify(case, row):
    if row['status'] == 'timed_out':
        return 'timeout'
    if row['status'] != 'completed' or row.get('exit_code') != 0:
        return 'error'
    result = json.loads(row['stdout'])
    if case != 'original' and not any(function == case for _, function, value in result['calls']):
        return 'untested'
    if result['pytest_exit'] == 1:
        return 'killed' if case != 'original' else 'error'
    return 'clean' if case == 'original' else 'survived'


def execute(invoke):
    if not Path('/runtime.json').is_file():
        return {'tool': 'mutmut', 'status': 'unavailable', 'code': 'optional_runtime_missing'}
    args = ('/bin/python3.12', '-I', '-S', '-B', '/mutmut_entry.py')
    row = measured(invoke, 'mutmut', (*args, 'generate'), 4)
    if row['status'] != 'completed':
        return row
    row.update(checks=[], baseline=[], outcomes={})
    try:
        generated = json.loads(row['stdout'])
        if row['exit_code'] != 0 or generated['version'] != '3.10.0':
            raise ValueError
        row.update(version=generated['version'], source=generated)
        for suite in ('weak', 'strong'):
            counts = dict.fromkeys(('killed', 'survived', 'untested', 'timeout', 'error'), 0)
            row['outcomes'][suite] = counts
            for case in ('original', 'debit', 'credit'):
                test = measured(invoke, 'mutmut-' + suite + '-' + case, (*args, case, suite), 2)
                for key in ('child_cpu_ms', 'wall_ms', 'timeout_seconds'):
                    row[key] += test[key]
                row['cumulative_child_peak_kib'] = max(row['cumulative_child_peak_kib'], test['cumulative_child_peak_kib'])
                outcome = classify(case, test)
                check = {'case': case, 'suite': suite, 'outcome': outcome}
                if outcome not in ('timeout', 'error'):
                    check['observed'] = json.loads(test['stdout'])
                elif outcome == 'error':
                    check['diagnostic'] = {key: test.get(key) for key in ('status', 'exit_code', 'stdout', 'stderr')}
                if case == 'original':
                    row['baseline'].append(check)
                    if outcome != 'clean':
                        row['stderr'] = test['stderr']
                        raise ValueError
                else:
                    counts[outcome] += 1
                    row['checks'].append(check)
        if any(c['timeout'] or c['error'] or c['untested'] for c in row['outcomes'].values()):
            raise ValueError
        row['code'] = 'mutation_sessions_measured'
    except (ValueError, KeyError, TypeError):
        row.update(status='failed', code='mutation_sessions_incomplete')
    return row
