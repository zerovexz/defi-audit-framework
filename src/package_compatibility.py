"""Preflight the actual source-only Solidity route; never resolve from the network."""
from hashlib import sha256
import json
from pathlib import PurePosixPath
import re
import tomllib

from foundation import Blocked, bounded_read, local_path
import package_gate


TOKEN = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|[A-Za-z_$][\w$]*|[^\s]')


def imports(text):
    tokens = [m.group() for m in TOKEN.finditer(text) if not m.group().startswith(('//', '/*'))]
    found = []
    index = 0
    while index < len(tokens):
        if tokens[index] != 'import':
            index += 1
            continue
        index += 1
        clause = []
        while index < len(tokens) and tokens[index] != ';':
            clause.append(tokens[index])
            index += 1
        strings = [token[1:-1] for token in clause if token[:1] in ('"', "'")]
        if index == len(tokens) or len(strings) != 1 or '\\' in strings[0]:
            raise Blocked('unreviewed_import_syntax')
        found.append(strings[0])
    return found


def resolve(source, imported):
    if not imported or imported.startswith(('/', '\\')) or ':' in imported or '\\' in imported:
        raise Blocked('nonlocal_import')
    components = imported.split('/')
    if not imported.startswith(('./', '../')):
        # Direct imports name exact source-map keys; normalization invents missing aliases.
        if any(part in ('', '.', '..') for part in components):
            raise Blocked('noncanonical_direct_import')
        return package_gate.relative_path(imported)
    parts = list(PurePosixPath(source).parent.parts)
    for part in components:
        if part in ('', '.'):
            continue
        if part == '..':
            if not parts:
                raise Blocked('import_outside_package')
            parts.pop()
        else:
            parts.append(part)
    return package_gate.relative_path('/'.join(parts))


def inspect(root, scope):
    if scope.get('type') != 'admitted_package' or scope.get('review') != 'recorded_relations':
        raise Blocked('workflow_requires_admitted_relation_package')
    plan, contents = package_gate.read_plan(root, scope['source'], scope['manifest_sha256'])
    source_files = {name: contents[name] for name in (*plan['sources'], *plan['tests'])}
    inventory = scope['inventory']
    configs = [name for name in inventory['manifests'] if name in ('foundry.toml', 'remappings.txt') or name.startswith('hardhat.config.')]
    directory = local_path(root, scope['source'])
    config = (bounded_read(local_path(directory, 'foundry.toml'), 65536) if 'foundry.toml' in configs else None)
    return inspect_sources(source_files, configs, config)


def inspect_sources(source_files, configs=(), foundry=None):
    """Share the same closure diagnostics with preparation before a manifest exists."""
    issues, edges = [], []
    for name, raw in source_files.items():
        try:
            for imported in imports(raw.decode('utf-8')):
                target = resolve(name, imported)
                edges.append({'source': name, 'import': imported, 'resolved': target,
                              'status': 'pinned' if target in source_files else 'missing'})
                if target not in source_files:
                    issues.append({'code': 'import_not_in_approved_closure', 'source': name, 'import': imported})
        except (Blocked, UnicodeError) as exc:
            issues.append({'code': str(exc) if isinstance(exc, Blocked) else 'invalid_source_encoding', 'source': name})
    # The runner does not stage repository configuration. Never imply it honored custom build settings.
    if 'remappings.txt' in configs:
        issues.append({'code': 'remappings_not_supported', 'source': 'remappings.txt'})
    if 'foundry.toml' in configs:
        try:
            config = tomllib.loads(foundry.decode('utf-8'))
            profiles = config.get('profile', {})
            if type(profiles) is not dict or type(profiles.get('default', {})) is not dict:
                raise ValueError
            profile = profiles.get('default', {})
        except (ValueError, UnicodeError):
            profile = {}
            issues.append({'code': 'invalid_foundry_configuration', 'source': 'foundry.toml'})
        declared = profile.get('solc', profile.get('solc_version'))
        if declared is not None and declared not in ('0.8.30', 'v0.8.30'):
            issues.append({'code': 'declared_compiler_not_supported', 'setting': 'solc', 'supported': '0.8.30'})
        for name, supported in [('optimizer', False), ('evm_version', 'cancun'), ('via_ir', False)]:
            if name in profile and (type(profile[name]) is not type(supported) or profile[name] != supported):
                issues.append({'code': 'build_setting_not_supported', 'setting': name})
        if profile.get('remappings') or profile.get('libraries'):
            issues.append({'code': 'remappings_or_linked_libraries_not_supported'})
    source_map = {name: {'content': raw.decode('utf-8', errors='replace')} for name, raw in source_files.items()}
    compiler_input = {'language': 'Solidity', 'sources': source_map, 'settings': {
        'evmVersion': 'cancun', 'outputSelection': {'*': {'*': ['abi', 'evm.bytecode.object']}}}}
    encoded = json.dumps(compiler_input, ensure_ascii=False).encode('utf-8')
    if len(encoded) > 256 * 1024:
        issues.append({'code': 'compiler_input_limit', 'bytes': len(encoded)})
    return {'status': 'ready' if not issues else 'unsupported', 'compiler': 'solc 0.8.30',
            'evm_revision': 'cancun', 'compiler_settings': compiler_input['settings'],
            'compiler_input_sha256': sha256(encoded).hexdigest(), 'compiler_input_bytes': len(encoded),
            'source_digests': {name: sha256(raw).hexdigest() for name, raw in source_files.items()},
            'dependency_resolution': 'closed_source_map_no_import_callback_no_network',
            'imports': edges, 'issues': issues, 'repository_configs_not_executed': configs,
            'limits': ['Repository scripts and package installers are not executed.',
                       'Optimizer, custom remappings, linked libraries and alternative EVM targets require separate support.',
                       'Source closure identity does not establish correctness of imported code.']}
