"""Create separate fixed dependency identities and explicit source/case admissions."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from package_preparation import encoded
from product_acceptance import put


def prepare():
    original = ROOT / 'fixtures/litesvm-system-transfer'
    current = ROOT / 'fixtures/solana-native'
    lock = (original / 'Cargo.lock').read_text()
    old = re.search(r'\[\[package\]\]\nname = "local-system-transfer"\n.*?(?=\n\[\[package\]\])', lock, re.S).group()
    new = old.replace('local-system-transfer', 'educational-solana-native').replace(
        ' "litesvm",', ' "litesvm",\n "serde_json",').replace(
        ' "solana-instruction-error",', ' "solana-instruction",\n "solana-instruction-error",').replace(
        ' "solana-signer",', ' "solana-program-runtime",\n "solana-signer",')
    # Cargo locks have lexicographically ordered packages, including the local root.
    chunks = lock.replace(old, new).split('[[package]]\n')
    chunks[1:] = sorted(chunks[1:], key=lambda x: tomllib.loads(x)['name'])
    lock_bytes = '[[package]]\n'.join(chunks).encode()
    put(current / 'Cargo.lock', lock_bytes)
    graph = json.loads((ROOT / 'tools/locks/litesvm-linux.json').read_bytes())
    graph.update(manifest_sha256=sha256((current / 'Cargo.toml').read_bytes()).hexdigest(),
                 lock_sha256=sha256(lock_bytes).hexdigest())
    packages = {(p['name'], p['version']) for p in graph['packages']}
    manifest = tomllib.loads((current / 'Cargo.toml').read_text())
    dependencies = []
    for name, value in manifest['dependencies'].items():
        version = (value if isinstance(value, str) else value['version']).removeprefix('=')
        assert (name, version) in packages
        dependencies.append(name + '@' + version)
    graph['root'] = {'name': 'educational-solana-native', 'version': '0.1.0', 'features': [],
        'dependencies': sorted(dependencies), 'targets': [{'name': 'educational-solana-native',
            'kind': ['bin'], 'crate_types': ['bin'], 'src_path': '/app/src/main.rs', 'edition': '2021'}]}
    put(ROOT / 'tools/locks/solana-native-linux.json', encoded(graph))
    profile = {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in (
        'fixtures/solana-native/Cargo.toml', 'fixtures/solana-native/Cargo.lock',
        'fixtures/solana-native/harness.rs', 'tools/locks/solana-native-linux.json')}
    put(ROOT / 'tools/locks/solana-native-profile.json', encoded(profile))
    modes = ['normal', 'missing-signer', 'wrong-authority', 'readonly', 'destination-readonly', 'alias',
        'missing-account', 'extra-account', 'wrong-owner', 'destination-owner', 'wrong-type', 'destination-type',
        'short-data', 'destination-short', 'long-data', 'executable', 'destination-executable',
        'bad-framing', 'short-framing', 'wrong-version', 'different-destination-authority']
    cases = [{'id': mode, 'mode': mode, 'balances': [100, 20], 'amounts': [17]} for mode in modes]
    cases.extend({'id': name, 'mode': 'normal', 'balances': balances, 'amounts': amounts} for name, balances, amounts in (
        ('zero', [100,20], [0]), ('insufficient', [100,20], [101]),
        ('overflow', [100,2**64-1], [1]), ('multi-success', [100,20], [17,9]),
        ('rollback-second', [100,20], [17,100]), ('rollback-overflow', [100,2**64-20], [17,4]),
        ('drain-source', [100,20], [100]), ('u64-boundary', [2**64-1,0], [2**64-1])))
    put(ROOT / 'assessments/solana-ledger/cases.json', encoded({'schema': 1, 'cases': cases}))
    source = ROOT / 'assessments/solana-ledger'
    admission = {'schema': 1, 'profile': 'native-ledger-v1', 'toolchain': '1.92.0',
        'files': {name: sha256((source / name).read_bytes()).hexdigest() for name in ('processor.rs', 'cases.json')},
        'profile_sha256': sha256(encoded(profile)).hexdigest()}
    put(source / 'solana-native.json', encoded(admission))
    return {'source': 'assessments/solana-ledger', 'manifest_sha256': sha256(encoded(admission)).hexdigest(),
        'profile_sha256': sha256(encoded(profile)).hexdigest(), 'cases': len(cases)}


if __name__ == '__main__':
    print(json.dumps(prepare()))
