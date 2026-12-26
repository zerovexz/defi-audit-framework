"""Host qualification of newly recorded Quint witnesses and fixed Circom proof receipts."""
from hashlib import sha256
import json

from foundation import Blocked
import circom_proof_evidence as historical_crypto


CONTAINMENT = {'egress_denied', 'host_paths_hidden', 'immutable_input', 'limits',
               'no_inherited_environment', 'scratch_writable', 'unprivileged_pid_namespace'}
PLANS = {'quint': {'modules': ['R'], 'engines': ['quint']},
         'circom-proof': {'modules': ['Q'], 'engines': ['circuit', 'circom-proof']}}


def same(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def qualify(mode, evidence):
    if (mode not in PLANS or evidence.get('schema') != 1 or evidence.get('status') != 'completed'
            or evidence.get('code') != 'model_suite_verified'
            or not same(evidence.get('containment'), dict.fromkeys(CONTAINMENT, True))
            or evidence.get('model_selection') != PLANS[mode] or evidence.get('solver_disagreements') != []):
        raise Blocked('advanced_model_execution_scope')
    tools = evidence['tools']
    expected = ['fraction-models', 'quint'] if mode == 'quint' else ['fraction-models', 'circom-r1cs', 'circom-proof']
    if ([row['tool'] for row in tools] != expected or any(row['status'] != 'completed' for row in tools)):
        raise Blocked('advanced_model_tools_incomplete')
    if mode == 'quint':
        from quint_trace_validation import validate_opposed_trace
        tool = tools[-1]
        text = tool['witness_itf_hex']
        if type(text) is not str or len(text) > 131072 or text != text.lower():
            raise Blocked('advanced_quint_witness_encoding')
        raw = bytes.fromhex(text)
        if raw.hex() != text:
            raise Blocked('advanced_quint_witness_encoding')
        checked = validate_opposed_trace(raw)
        expected_checks = [
            {'case': 'partition', 'verdict': 'sampled_invariants_hold', 'seed': 42, 'samples': 12, 'steps': 4},
            {'case': 'opposed', 'verdict': 'sampled_invariant_rejected', 'seed': 42,
             'states': checked['states'], 'terminal': checked['terminal'], 'validation': checked}]
        if not same(tool.get('checks'), expected_checks) or tool.get('validation_errors') != []:
            raise Blocked('advanced_quint_validation_mismatch')
        outcomes = tool['outcomes']
        if ([row['tool'] for row in outcomes] != ['quint-partition', 'quint-opposed']
                or any(row['status'] != 'completed' or type(row.get('exit_code')) is not int for row in outcomes)
                or outcomes[0].get('stderr') != '' or outcomes[1].get('stderr') != 'error: Invariant violated\n'
                or outcomes[0]['exit_code'] != 0 or '[ok] No violation found' not in outcomes[0]['stdout']
                or outcomes[1]['exit_code'] != 1 or '[violation]' not in outcomes[1]['stdout']):
            raise Blocked('advanced_quint_recorder_disagreement')
        return {'status': 'verified', 'kind': 'sampled_model', 'full_witness': checked,
                'witness_sha256': sha256(raw).hexdigest(), 'controls': 2,
                'limitations': tool['limitations']}
    _, compiler, tool = tools
    if (tool.get('source') != historical_crypto.BINARIES
            or tool.get('version') != 'gnark 0.16.5 / BN254 Groth16'
            or tool.get('code') != 'circom_proof_observed'
            or tool.get('measurement_status') != 'recorded'):
        raise Blocked('advanced_crypto_identity')
    outcomes = tool['outcomes']
    if ([row['tool'] for row in outcomes] != ['circom-groth16', 'circom-replay']
            or any(row['status'] != 'completed' or not same(row.get('exit_code'), 0)
                   or row.get('stderr') != '' for row in [compiler, *outcomes])):
        raise Blocked('advanced_crypto_runtime_incomplete')
    data, replay = [json.loads(row['stdout'], object_pairs_hook=historical_crypto.unique) for row in outcomes]
    historical_crypto.grade_compiler(compiler, tool, data)
    # Preserve the older authoritative host grader; the new adapter supplies richer per-control fields.
    legacy_shape = dict(tool, checks=[{key: row[key] for key in ('property', 'control', 'outcome')}
                                     for row in tool['checks']])
    checks = historical_crypto.grade_controls(legacy_shape, data, replay)
    return {'status': 'verified', 'kind': 'cryptographic_verification', 'controls': checks,
            'vk_sha256': tool['vk_sha256'], 'trust': tool['trust'],
            'limits': historical_crypto.LIMITATIONS,
            'distinct_contribution': 'Earlier adapter rejection of malformed control relationships and measurement errors; '
                                     'the existing host grader already checks the core proof relationships.'}
