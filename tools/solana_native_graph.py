"""Cross-check the separately admitted native SVM dependency graph including root edges."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from litesvm_preflight import GRAPH_SHA, REGISTRY, ROOT, inspect, verified
from foundation import Blocked, bounded_read, local_path


def verify_graph(graph, metadata):
    expected = {(p['name'], p['version']): p for p in graph['packages']}
    nodes = {node['id']: node for node in metadata['resolve']['nodes']}
    names = {p['id']: p['name'] + '@' + p['version'] for p in metadata['packages']}
    root = metadata['resolve']['root']
    root_row = graph.get('root', {'name': 'local-system-transfer', 'version': '0.1.0', 'features': [],
        'dependencies': ['litesvm@0.15.2', 'solana-account@4.3.1', 'solana-address@2.6.1',
            'solana-instruction-error@2.4.0', 'solana-keypair@3.1.2', 'solana-message@4.4.0',
            'solana-signer@3.0.1', 'solana-system-interface@3.2.0', 'solana-system-program@4.1.2',
            'solana-transaction@4.1.5', 'solana-transaction-error@3.3.1'],
        'targets': [{'name': 'local-system-transfer', 'kind': ['bin'], 'crate_types': ['bin'],
                     'src_path': '/app/src/main.rs', 'edition': '2021'}]})
    if (names.get(root) != root_row['name'] + '@' + root_row['version'] or names.keys() != nodes.keys()
            or len(names) != len(expected) + 1 or len(metadata['packages']) != len(names)):
        raise Blocked('litesvm_resolution_mismatch')
    for pkg in metadata['packages']:
        if pkg['id'] == root:
            targets = [{key: target[key] for key in ('name','kind','crate_types','src_path','edition')}
                       for target in pkg['targets']]
            if (pkg['source'] is not None or pkg['manifest_path'] != '/app/Cargo.toml'
                    or targets != root_row['targets'] or sorted(nodes[root]['features']) != root_row['features']
                    or sorted(names[dep] for dep in nodes[root]['dependencies']) != root_row['dependencies']):
                raise Blocked('litesvm_root_mismatch')
            continue
        key = pkg['name'], pkg['version']
        row = expected.pop(key)
        node = nodes[pkg['id']]
        folder = Path('/vendor') / '-'.join(key)
        targets = {kind: Path(target['src_path']).relative_to(folder).as_posix()
                   for target in pkg['targets'] for kind in target['kind'] if kind in ('custom-build', 'proc-macro')}
        if (pkg['source'] != REGISTRY or pkg['manifest_path'] != str(folder / 'Cargo.toml')
                or not row['license'] or pkg['license'] != row['license'] or pkg['links'] != row['links']
                or pkg['rust_version'] != row['rust'] or targets != row['targets']
                or sorted(node['features']) != row['features']
                or sorted(names[dep] for dep in node['dependencies']) != row['dependencies']):
            raise Blocked('litesvm_dependency_mismatch ' + names[pkg['id']])
    if expected:
        raise Blocked('litesvm_missing_dependencies')


def publish(path):
    binary = bounded_read(path, 128 << 20)
    if binary[:6] != b'\x7fELF\x02\x01' or binary[18:20] != b'\x3e\x00':
        raise Blocked('litesvm_invalid_binary')
    runtime = local_path(ROOT, 'tools/vault-runtime/litesvm-system-transfer')
    if runtime.exists():
        if bounded_read(runtime, 128 << 20) != binary:
            raise Blocked('litesvm_reproduction_mismatch')
    else:
        with runtime.open('xb') as output:
            output.write(binary)
    print(json.dumps({'status': 'built', 'binary_sha256': sha256(binary).hexdigest(),
                      'bytes': len(binary), 'graph_sha256': GRAPH_SHA}))


if __name__ == '__main__':
    action, argument = sys.argv[1:]
    path = Path(argument)
    if action == 'stage':
        inspect(ROOT, path)
        (path / 'app/.cargo/config.toml').write_text(
            '[source.crates-io]\nreplace-with = "local"\n[source.local]\ndirectory = "/vendor"\n')
    elif action == 'verify':
        raw = sys.stdin.buffer.read((8 << 20) + 1)
        if len(raw) > 8 << 20:
            raise Blocked('litesvm_metadata_too_large')
        verify_graph(json.loads(verified(path.parent, path.name, GRAPH_SHA, 256 << 10)), json.loads(raw))
    elif action == 'publish':
        publish(path)
    else:
        sys.exit(2)
