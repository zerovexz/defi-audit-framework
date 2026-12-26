"""Prepare immutable draft approvals from explicit files and separately authored assertions."""
from hashlib import sha256
import json
import re

from foundation import Blocked, bounded_read, local_path
import defensive_catalog
import ingestion
import model_scope
import native_cases
import package_compatibility
import package_gate
import spec_library
import verification
import vault
import vyper_package
import workflow_plan
import workflow_runtime


PATH = re.compile(r'specifications/preparations/[a-z][a-z0-9-]{0,39}\.json')
INTERFACE = re.compile(r'specifications/interfaces/[a-z][a-z0-9-]{0,47}\.json')
SETTINGS = {'solidity': {'compiler': '0.8.30', 'evm_revision': 'cancun', 'optimizer': False, 'via_ir': False},
            'vyper': {'compiler': '0.4.3', 'evm_revision': 'cancun'},
            'native-go': {'wire_format': 'three-account-u64'},
            'native-rust': {'wire_format': 'three-account-u64'},
            'solana-system': {'runtime': '0.15.2', 'system_program': '4.1.2'}}


def encoded(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True).encode('ascii') + b'\n'


def pinned(root, path, pin, pattern):
    if not verification.matches(pattern, path) or not verification.matches(verification.DIGEST, pin):
        raise Blocked('invalid_preparation_pin')
    try:
        raw = bounded_read(local_path(root, path), verification.PLAN_BYTES if pattern is INTERFACE else 65536)
    except Blocked:
        raise Blocked('preparation_json_file_limit_or_type') from None
    if sha256(raw).hexdigest() != pin:
        raise Blocked('preparation_digest_mismatch')
    return json.loads(raw, object_pairs_hook=package_gate.unique_fields)


def interface(root, request):
    verification.fields(request, ('path', 'sha256'))
    value = pinned(root, request['path'], request['sha256'], INTERFACE)
    verification.fields(value, ('schema', 'description', 'route', 'provenance', 'recording_order', 'measurements', 'checks'))
    if type(value['schema']) is not int or value['schema'] != 1 or not verification.description(value['provenance']):
        raise Blocked('invalid_specification_interface')
    return value


def draft_plan(root, recipe, policy, manifest, digest):
    plan = {'schema': 2, 'description': policy['description'], 'packages': {recipe['alias']: {
        'project': recipe['project'], 'route': recipe['route'], 'manifest_sha256': manifest,
        'input_sha256': digest, 'measurements': policy['measurements']}},
        'checks': [dict(row, package=recipe['alias']) for row in policy['checks']]}
    requirements = {row['id'] for row in spec_library.latest(root)['requirements']}
    requirements.update(row['id'] for row in defensive_catalog.gaps(root)['gaps'])
    return verification.validate(plan, requirements)


def output_issues(root, path, value):
    raw = encoded(value)
    limit = verification.PLAN_BYTES if verification.matches(verification.PLAN, path) else 65536
    if len(raw) > limit:
        return [{'code': 'preparation_output_limit', 'path': path}]
    target = local_path(root, path)
    if target.exists() and bounded_read(target, limit) != raw:
        return [{'code': 'existing_draft_differs', 'path': path}]
    return []


def preview(root, path, pin):
    recipe = pinned(root, path, pin, PATH)
    verification.fields(recipe, ('schema', 'name', 'description', 'project', 'alias', 'route', 'profile',
                                 'source', 'source_root', 'files', 'settings', 'interface', 'unassessed'))
    if (type(recipe['schema']) is not int or recipe['schema'] != 1
            or not verification.matches(re.compile(r'[a-z][a-z0-9-]{0,39}'), recipe['name'])
            or not verification.matches(re.compile(r'[a-z][a-z0-9-]{0,39}'), recipe['project'])
            or not verification.matches(verification.NAME, recipe['alias'])
            or recipe['route'] not in SETTINGS or not verification.description(recipe['description'])
            or type(recipe['unassessed']) is not list or len(recipe['unassessed']) > 32
            or any(not verification.description(item) for item in recipe['unassessed'])):
        raise Blocked('invalid_preparation_recipe')
    route, source = recipe['route'], recipe['source']
    policy = interface(root, recipe['interface'])
    if policy['route'] != route:
        raise Blocked('specification_interface_route_mismatch')
    if type(policy['checks']) is not list or any(type(row) is not dict or 'package' in row for row in policy['checks']):
        raise Blocked('single_package_interface_required')
    plan = draft_plan(root, recipe, policy, '0' * 64, '0' * 64)
    order = policy['recording_order']
    if (type(order) is not list or (route == 'solidity' and (len(order) != len(policy['measurements'])
            or any(type(label) is not str for label in order) or set(order) != policy['measurements'].keys()))
            or (route != 'solidity' and order)):
        raise Blocked('explicit_recorder_order_required')
    verification.fields(recipe['files'], ('sources', 'tests', 'documentation'))
    if type(recipe['settings']) is not dict:
        raise Blocked('invalid_compiler_settings')
    issues = [{'code': 'profile_setting_not_supported', 'setting': key,
               'requested': recipe['settings'].get(key), 'supported': SETTINGS[route].get(key)}
              for key in sorted(recipe['settings'].keys() | SETTINGS[route].keys())
              if type(recipe['settings'].get(key)) is not type(SETTINGS[route].get(key))
              or recipe['settings'].get(key) != SETTINGS[route].get(key)]
    expected_profile = 'recorded-relations' if route == 'solidity' else workflow_runtime.PROFILES[route]
    if recipe['profile'] != expected_profile:
        issues.append({'code': 'execution_profile_not_supported', 'supported': expected_profile})
    contents, roles = {}, {}
    directory = ingestion.repository_path(root, source) if source is not None else None
    total = 0
    for role, maximum in [('sources', 32), ('tests', 2), ('documentation', 8)]:
        names = recipe['files'][role]
        if type(names) is not list or len(names) > maximum:
            raise Blocked('invalid_preparation_file_list')
        roles[role] = {}
        for name in names:
            package_gate.relative_path(name)
            if directory is None or name.casefold() in {key.casefold() for key in contents}:
                raise Blocked('duplicate_or_unscoped_preparation_file')
            raw = bounded_read(local_path(directory, name), package_gate.DEP_LIMIT)
            total += len(raw)
            if total > 512 * 1024:
                raise Blocked('preparation_source_limit')
            contents[name] = raw
            roles[role][name] = sha256(raw).hexdigest()
    generated = {}
    compatibility = {'profile': recipe['profile'], 'dependency_resolution': 'existing_pinned_offline_profile'}
    if route == 'solidity':
        source_root = package_gate.relative_path(recipe['source_root'])
        if (not roles['sources'] or len(roles['tests']) != 1
                or any(not name.startswith(source_root + '/') or not name.endswith('.sol') for name in roles['sources'])
                or any(not name.endswith('.sol') for name in roles['tests'])):
            raise Blocked('solidity_source_and_recorder_required')
        if 'recording-schema.json' in contents:
            raise Blocked('generated_recording_schema_collision')
        recording = {'schema': 1, 'checks': [{'property': fact['property'], 'operator': 'equal',
            'origin': fact['origin'], 'symbol': 'test_RecordObservations',
            'assumptions': 'Raw recorder row only; expected behavior is supplied by the independent assertion plan.'}
            for fact in (policy['measurements'][label] for label in order)],
            'limitations': ['Recorder operands do not define financial expectations.']}
        generated[source + '/recording-schema.json'] = recording
        roles['documentation']['recording-schema.json'] = sha256(encoded(recording)).hexdigest()
        manifest = {'schema': 2, 'compiler': '0.8.30',
                    'build': 'Foundry' if 'foundry.toml' in roles['documentation'] else 'solc', 'source_root': source_root,
                    **roles, 'review': 'recorded_relations', 'category': 'raw-measurements',
                    'specification': 'recording-schema.json', 'scan': None}
        configs = [name for name in ingestion.files_in(directory) if name in ('foundry.toml', 'remappings.txt')
                   or name.startswith('hardhat.config.')]
        config = bounded_read(local_path(directory, 'foundry.toml'), 65536) if 'foundry.toml' in configs else None
        compatibility = package_compatibility.inspect_sources(
            {name: contents[name] for name in (*roles['sources'], *roles['tests'])}, configs, config)
        issues.extend(compatibility['issues'])
        manifest_name = 'assessment.json'
    elif route == 'vyper':
        if (set(contents) != {'Custody.vy', 'Settlement.vy', 'CustodyABI.vyi'} or roles['tests']
                or roles['documentation'] or recipe['source_root'] is not None):
            raise Blocked('vyper_settlement_requires_exact_closed_files')
        request = vyper_package.standard_sources(directory, roles['sources'], vyper_package.SETTLEMENT_ENTRIES)
        compatibility.update(compiler_input_sha256=sha256(request).hexdigest(), compiler_input_bytes=len(request),
                             compiler='Vyper 0.4.3', evm_revision='cancun', source_digests=roles['sources'])
        manifest = {'schema': 3, 'compiler': '0.4.3', 'profile': 'settlement-v1', 'files': roles['sources']}
        manifest_name = vyper_package.MANIFEST
    elif route in ('native-go', 'native-rust'):
        if set(contents) != {native_cases.MANIFEST} or roles['tests'] or roles['documentation'] or recipe['source_root'] is not None:
            raise Blocked('native_preparation_requires_data_manifest_only')
        data = native_cases.read(contents[native_cases.MANIFEST])
        compatibility.update(unit=data['unit'], schema=data['schema'], compilation='fixed_processors_only')
        manifest = data
        manifest_name = native_cases.MANIFEST
    else:
        if source is not None or contents or recipe['source_root'] is not None:
            raise Blocked('solana_profile_does_not_admit_package_source')
        manifest = None
        manifest_name = None
        compatibility['source_inputs'] = 'existing pinned System Program scenario'
    if manifest_name is not None and route not in ('native-go', 'native-rust'):
        generated[source + '/' + manifest_name] = manifest
    manifest_pin = (sha256(encoded(manifest)).hexdigest() if route in ('solidity', 'vyper')
                    else sha256(contents[native_cases.MANIFEST]).hexdigest() if manifest_name else model_scope.CATALOG_PIN)
    plan['packages'][recipe['alias']]['manifest_sha256'] = manifest_pin
    for name, value in generated.items():
        issues.extend(output_issues(root, name, value))
    result = {'schema': 1, 'status': 'ready_for_review' if not issues else 'unsupported',
              'recipe': {'path': path, 'sha256': pin}, 'description': recipe['description'], 'route': route,
              'source_digests': roles, 'manifest_sha256': manifest_pin, 'compatibility': compatibility,
              'issues': issues, 'interface': recipe['interface'], 'specification_provenance': policy['provenance'],
              'assertion_draft': plan, 'draft_files': generated,
              'assertion_path': 'specifications/assurance/' + recipe['name'] + '.json',
              'workflow_path': 'specifications/workflows/' + recipe['name'] + '.json',
              'unassessed': recipe['unassessed'], 'execution': 'none; write drafts then review and approve the exact workflow digest',
              'input_pin': 'calculated after immutable manifest publication', 'specification_review': 'human_review_required',
              'network': False, 'provider_calls': 0}
    result['preparation_sha256'] = verification.assessment_digest(result)
    return result, recipe, policy


def put(root, path, value):
    target = local_path(root, path)
    raw = encoded(value)
    limit = verification.PLAN_BYTES if verification.matches(verification.PLAN, path) else 65536
    if len(raw) > limit:
        raise Blocked('preparation_output_limit')
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if bounded_read(target, limit) != raw:
            raise Blocked('existing_draft_differs ' + path)
    else:
        with target.open('xb') as stream:
            stream.write(raw)
    return sha256(raw).hexdigest()


def prepare(root, path, pin, *, write=False, preview_pin=None):
    result, recipe, policy = preview(root, path, pin)
    if not write:
        if preview_pin is not None:
            raise Blocked('preview_pin_requires_write_drafts')
        return result
    if preview_pin != result['preparation_sha256']:
        raise Blocked('exact_preparation_preview_pin_required')
    if result['issues']:
        raise Blocked('preparation_incompatible')
    for name, value in result['draft_files'].items():
        put(root, name, value)
    route, manifest = recipe['route'], result['manifest_sha256']
    if route == 'solidity':
        scope = package_gate.make_scope(root, recipe['project'], recipe['source'], manifest)
        kind = 'vault-package'
        binding = {'mode': 'execute', 'source': recipe['source'], 'manifest_sha256': manifest}
    else:
        arguments = ({'vyper': (recipe['source'], manifest)} if route == 'vyper'
                     else {'native': (recipe['source'], manifest)} if route.startswith('native-') else {})
        module, engine = ('E', 'vyper-admitted') if route == 'vyper' else ('P', 'native-admitted' if arguments else 'litesvm')
        scope = model_scope.scope(root, recipe['project'], [module], [engine], **arguments)
        kind = 'vault-models'
        binding = {'mode': 'execute', 'profile': recipe['profile']}
        if arguments:
            binding.update(source=recipe['source'], manifest_sha256=manifest)
    assertions = draft_plan(root, recipe, policy, manifest, vault.input_digest(root, kind, scope))
    assertion_pin = put(root, result['assertion_path'], assertions)
    workflow = {'schema': 1, 'description': recipe['description'],
                'assertions': {'path': result['assertion_path'], 'sha256': assertion_pin},
                'packages': {recipe['alias']: binding}, 'unassessed': recipe['unassessed']}
    workflow_pin = put(root, result['workflow_path'], workflow)
    approved_preview = workflow_plan.preview(workflow_plan.read(root, result['workflow_path'], workflow_pin))
    return {'schema': 1, 'status': 'drafts_written', 'preparation_sha256': preview_pin,
            'workflow': {'path': result['workflow_path'], 'sha256': workflow_pin},
            'approval_preview': approved_preview, 'specification_review': 'human_review_required',
            'network': False, 'provider_calls': 0, 'jobs_submitted': 0}
