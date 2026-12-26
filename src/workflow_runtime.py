"""Bind existing isolated runtime profiles without broadening their admission policy."""
import engine_results
from foundation import Blocked
import model_scope
import verification
import vault


PROFILES = {'vyper': 'settlement-v1', 'native-go': 'three-account-u64',
            'native-rust': 'three-account-u64', 'solana-system': 'solana-system-transfer'}


def prepare(root, package, binding):
    route = package['route']
    if route not in PROFILES or binding.get('profile') != PROFILES[route]:
        raise Blocked('workflow_execution_profile_not_supported')
    verification.fields(binding, ('mode', 'profile') if route == 'solana-system'
                        else ('mode', 'profile', 'source', 'manifest_sha256'))
    if route == 'solana-system':
        scope = model_scope.scope(root, package['project'], ['P'], ['litesvm'])
        manifest = scope['manifest_sha256']
        contribution = 'Fresh execution of the pinned native System Program scenario.'
        limits = ['Fixed three-account scenario only; no supplied SBF source, CPI, SPL or cluster access.']
    else:
        if binding['manifest_sha256'] != package['manifest_sha256']:
            raise Blocked('workflow_manifest_pin_mismatch')
        admission = (binding['source'], binding['manifest_sha256'])
        if route == 'vyper':
            scope = model_scope.scope(root, package['project'], ['E'], ['vyper-admitted'], vyper=admission)
            if scope['vyper_package']['profile'] != 'settlement-v1':
                raise Blocked('workflow_requires_vyper_settlement_profile')
            manifest = scope['vyper_package']['sha256']
            contribution = 'Compile the approved Vyper closure and execute both components in the fixed EVM recorder.'
            limits = ['Vyper 0.4.3, Cancun and the fixed custody/settlement ABI and 19-row recorder only.',
                      'Compiler diagnostics and financial assertions have separate outcomes.']
        else:
            scope = model_scope.scope(root, package['project'], ['P'], ['native-admitted'], native=admission)
            manifest = scope['native_package']['sha256']
            contribution = 'Fresh Go and Rust execution of approved data through the existing pinned processors.'
            limits = ['No supplied Go or Rust implementation is compiled.',
                      'The two language selectors share one execution job when bound to the same scope.']
    if manifest != package['manifest_sha256']:
        raise Blocked('workflow_manifest_pin_mismatch')
    digest = vault.input_digest(root, 'vault-models', scope)
    if digest != package['input_sha256']:
        raise Blocked('workflow_input_pin_mismatch')
    registry = engine_results.describe(root)
    steps = [{'engine': name, 'role': 'required',
              'status': 'selected' if registry[name]['status'] == 'available' else 'unavailable',
              'missing_dependencies': registry[name]['missing_dependencies'],
              'limitation': registry[name]['limitation'], 'shared_components': registry[name]['shared_components']}
             for name in scope['engines']]
    ready = all(row['status'] == 'selected' for row in steps)
    compatibility = {'status': 'ready' if ready else 'unsupported', 'profile': binding['profile'],
                     'contribution': contribution, 'limits': limits,
                     'dependency_resolution': 'existing_pinned_offline_profile', 'issues': []}
    if route == 'vyper':
        compatibility.update(compiler='Vyper 0.4.3', evm_revision='cancun',
                             source_digests=scope['vyper_package']['files'])
    return {'mode': 'execute', 'scope': scope, 'job_kind': 'vault-models', 'input_sha256': digest,
            'compatibility': compatibility, 'engines': steps, 'status': compatibility['status']}
