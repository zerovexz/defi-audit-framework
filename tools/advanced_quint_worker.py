"""Retain and validate a complete sampled Quint witness inside the existing jail."""
from pathlib import Path

from amm_worker import measured
from phase26_engines import QUINT_INPUT, QUINT_TESTS, summarize
from quint_trace_validation import MAX_TRACE_BYTES, TraceValidationError, validate_opposed_trace


def simulate(invoke):
    node = '/bin/node'
    cli = '/packages/quint/node_modules/@informalsystems/quint/dist/src/cli.js'
    if not Path(node).is_file() or not Path(cli).is_file():
        return {'tool': 'quint', 'status': 'unavailable', 'code': 'optional_runtime_missing'}
    rows, checks, errors = [], [], []
    witness = None
    for case, invariants in QUINT_TESTS.items():
        trace = Path('/scratch', case + '.itf.json')
        arguments = (node, cli, 'run', str(QUINT_INPUT), '--backend=typescript', '--seed=42',
                     '--max-samples=12', '--max-steps=4', '--verbosity=2', '--out-itf', str(trace),
                     '--invariants', *invariants)
        row = measured(invoke, 'quint-' + case, arguments, 5)
        rows.append(row)
        try:
            raw = None
            if case == 'opposed' and trace.is_file() and not trace.is_symlink() and trace.stat().st_size <= MAX_TRACE_BYTES:
                raw = trace.read_bytes()
                witness = raw.hex()
            if row.get('status') != 'completed' or type(row.get('exit_code')) is not int:
                raise TraceValidationError('quint_execution_incomplete')
            stdout = row.get('stdout')
            expected_stderr = '' if case == 'partition' else 'error: Invariant violated\n'
            if type(stdout) is not str or row.get('stderr') != expected_stderr:
                raise TraceValidationError('quint_recorder_output')
            if case == 'partition':
                if row['exit_code'] != 0 or '[ok] No violation found' not in stdout:
                    raise TraceValidationError('partition_recorder_disagreement')
                checks.append({'case': case, 'verdict': 'sampled_invariants_hold',
                               'seed': 42, 'samples': 12, 'steps': 4})
            else:
                if row['exit_code'] != 1 or '[violation]' not in stdout:
                    raise TraceValidationError('opposed_recorder_disagreement')
                if raw is None:
                    raise TraceValidationError('opposed_trace_unavailable')
                validated = validate_opposed_trace(raw)
                checks.append({'case': case, 'verdict': 'sampled_invariant_rejected', 'seed': 42,
                               'states': validated['states'], 'terminal': validated['terminal'],
                               'validation': validated})
        except (TraceValidationError, OSError, ValueError, TypeError) as error:
            errors.append({'case': case, 'reason': str(error)})
    accepted = not errors and len(checks) == 2
    result = summarize('quint', '0.35.0 TypeScript simulator', rows, checks if accepted else [],
                       'sampled_settlement_controls_verified' if accepted else 'sampled_settlement_controls_incomplete')
    if not accepted:
        result['status'] = 'failed'
    result.update(witness_itf_hex=witness, validation_errors=errors,
                  evidence_kind='sampled_model',
                  limitations=['Twelve seeded samples with at most four transitions; no exhaustive or liveness proof.',
                               'Successful partition sampling does not supply a counterexample witness.'])
    return result
