"""Prepare an ordinary package recipe from explicit source and reviewed interface inputs."""
from collections import deque
from hashlib import sha256
import json
from pathlib import PurePosixPath
import re

from foundation import Blocked, bounded_read, local_path
import ingestion
import package_compatibility
import package_preparation
import native_cases
import workflow_runtime
from package_gate import DEP_LIMIT


def inspect(root, source):
    inventory = ingestion.inventory(root, source)
    files = inventory['sources']
    solidity = [name for name in files if name.endswith('.sol')]
    inputs = {name: bounded_read(local_path(local_path(root, source), name), 256*1024) for name in solidity}
    configs = [name for name in inventory['manifests'] if name in ('foundry.toml', 'remappings.txt') or name.startswith('hardhat.config.')]
    foundry = bounded_read(local_path(local_path(root, source), 'foundry.toml'), 65536) if 'foundry.toml' in configs else None
    compatibility = package_compatibility.inspect_sources(inputs, configs, foundry) if solidity else None
    routes = {
        'Solidity': 'Closed source map, solc0.8.30/Forge, independently supplied observer and typed assertions.',
        'Vyper': 'Pinned0.4.3 settlement ABI; general package interfaces require separate qualification.',
        'Rust': 'Stdlib source route and separately approved loaded SBF/CPI profiles; no generic Anchor admission.',
        'Go': 'Approved offline stdlib package route; arbitrary dependencies require pinned closure.',
        'Move': 'Unsupported execution.', 'Cairo': 'Unsupported execution.',
        'Circom': 'Separately pinned circuit profiles; production setup trust unresolved.',
    }
    return {'schema': 1, 'source': source, 'status': 'specification_required', 'inventory': inventory,
        'languages': [{'language': language, 'supported_scope': routes.get(language, 'Unsupported execution.')} for language in inventory['languages']],
        'compatibility': compatibility, 'suggested_requirements': [],
        'required_inputs': ['Explicit protocol policy and assumptions', 'Approved runtime recorder', 'Separately authored typed observation/assertion interface'],
        'missing_specifications': True, 'engines_executed': [], 'verified_findings': [], 'ai_observations': [],
        'limits': ['Metadata and compatibility diagnostics only; source names do not establish requirement applicability.',
                   'Repository scripts, installers and network resolution are not run.']}


def selected_sources(directory, sources, recorder, entries, bindings):
    """Select a finite local closure without making a compiler or dependency callback."""
    eligible = set(sources)
    visited = set(entries)
    if len(visited) != len(entries) or not visited <= eligible:
        raise Blocked('intake_entries_must_be_distinct_production_paths')
    if len(visited) > 32:
        raise Blocked('intake_source_limit')
    queue = deque(sorted(visited))
    if recorder is not None:
        queue.append(recorder)
    total = 0
    while queue:
        file = queue.popleft()
        raw = bounded_read(local_path(directory, file), DEP_LIMIT)
        total += len(raw)
        if total > 512 * 1024:
            raise Blocked('intake_source_limit')
        if sha256(raw).hexdigest() != bindings[file]:
            raise Blocked('intake_source_changed')
        try:
            imported = package_compatibility.imports(raw.decode('utf-8'))
        except UnicodeDecodeError as exc:
            raise Blocked('intake_invalid_source_encoding') from exc
        for item in imported:
            target = package_compatibility.resolve(file, item)
            if target not in eligible:
                raise Blocked('intake_import_not_in_production_inventory')
            if target not in visited:
                visited.add(target)
                if len(visited) > 32:
                    raise Blocked('intake_source_limit')
                queue.append(target)
    return sorted(visited)


def draft(root, source, name, interface, interface_pin, recorder=None, write=False, *, entries=()):
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,39}', name):
        raise Blocked('intake_name')
    inventory = ingestion.inventory(root, source)
    policy = package_preparation.interface(root, {'path': interface, 'sha256': interface_pin})
    route = policy.get('route')
    bindings = inventory['file_sha256'].copy()
    if entries and route != 'solidity':
        raise Blocked('intake_entries_only_supported_for_solidity')
    if route == 'solidity':
        if recorder not in bindings or not recorder.endswith('.sol'):
            raise Blocked('intake_explicit_recorder_required')
        sources = [file for file in inventory['sources'] if file.endswith('.sol') and file != recorder]
        if entries:
            sources = selected_sources(local_path(root, source), sources, recorder, entries, bindings)
            bindings = {file: bindings[file] for file in (*sources, recorder)}
        if not sources or len(sources) > 32 or any(PurePosixPath(file).parent == PurePosixPath('.') for file in sources):
            raise Blocked('intake_source_root_required')
        common = list(PurePosixPath(sources[0]).parts[:-1])
        for file in sources[1:]:
            parts = PurePosixPath(file).parts[:-1]
            common = common[:next((i for i, (a, b) in enumerate(zip(common, parts)) if a != b), min(len(common), len(parts)))]
        if not common:
            raise Blocked('intake_single_source_root_required')
        source_root, tests, profile = '/'.join(common), [recorder], 'recorded-relations'
    elif route in ('vyper', 'native-go', 'native-rust'):
        if recorder is not None:
            raise Blocked('intake_fixed_profile_has_no_supplied_recorder')
        sources = ['Custody.vy', 'Settlement.vy', 'CustodyABI.vyi'] if route == 'vyper' else [native_cases.MANIFEST]
        directory = local_path(root, source)
        for file in sources:
            raw = bounded_read(local_path(directory, file), DEP_LIMIT)
            bindings[file] = sha256(raw).hexdigest()
        source_root, tests, profile = None, [], workflow_runtime.PROFILES[route]
    else:
        raise Blocked('intake_draft_route_not_supported')
    recipe = {'schema': 1, 'name': name, 'project': name, 'alias': 'package', 'route': route,
        'profile': profile, 'description': 'Local package against explicitly supplied reviewed observation interface.',
        'source': source, 'source_root': source_root,
        'files': {'sources': sources, 'tests': tests, 'documentation': []},
        'settings': package_preparation.SETTINGS[route], 'interface': {'path': interface, 'sha256': interface_pin},
        'unassessed': ['Requirements and input domains beyond the supplied reviewed observation interface.']}
    raw = package_preparation.encoded(recipe)
    path = 'specifications/preparations/' + name + '.json'
    result = {'schema': 1, 'status': 'recipe_preview', 'recipe': recipe, 'path': path, 'sha256': sha256(raw).hexdigest(),
        'source_bindings': bindings, 'execution_performed': False,
        'next_command': f'python -I -S -B src/assessment.py prepare-package --file {path} --sha256 {sha256(raw).hexdigest()}',
        'limits': ['Financial assumptions come only from the explicit interface. Full preparation preview and approval remain required.']}
    if write:
        target = local_path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.read_bytes() != raw:
                raise Blocked('intake_existing_recipe_differs')
        else:
            with target.open('xb') as output:
                output.write(raw)
        result['status'] = 'recipe_written'
    return result
