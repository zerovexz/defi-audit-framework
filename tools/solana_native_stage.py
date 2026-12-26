"""Stage only explicitly pinned native educational inputs; keep the older fixture intact."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked, bounded_read, local_path
from solana_native_graph import verify_graph
from package_preparation import encoded
from product_acceptance import put
import solana_native


def stage(jail, source, pin):
    entries, approval = solana_native.approve(ROOT, source, pin)
    pins, contents = solana_native.pinned_profile(ROOT)
    for name, target in [('Cargo.toml','app/Cargo.toml'), ('Cargo.lock','app/Cargo.lock'),
                         ('harness.rs','app/src/main.rs')]:
        (jail / target).write_bytes(contents['fixtures/solana-native/' + name])
    (jail / 'app/src/processor.rs').write_bytes(entries['processor.rs'])
    (jail / 'graph.json').write_bytes(contents['tools/locks/solana-native-linux.json'])


def publish(path, source, pin):
    _, approval = solana_native.approve(ROOT, source, pin)
    pins, _ = solana_native.pinned_profile(ROOT)
    binary = bounded_read(path, 128 << 20)
    if binary[:6] != b'\x7fELF\x02\x01' or binary[18:20] != b'\x3e\x00':
        raise Blocked('invalid_solana_native_binary')
    destination = ROOT / 'runs/solana-native' / pin
    put(destination / 'program', binary)
    result = {'schema': 1, 'status': 'built', 'source': source, 'manifest_sha256': pin,
        'profile_sha256': solana_native.PROFILE_PIN, 'build_inputs': pins,
        'binary_sha256': sha256(binary).hexdigest(), 'bytes': len(binary),
        'toolchain': '1.92.0', 'route': 'native-builtin-educational',
        'boundary': 'Custom Rust source compiled for the host and registered as an SVM native builtin. No SBF or deployment equivalence.'}
    put(destination / 'build.json', encoded(result))
    print(json.dumps(result))


def runtime(jail, source, pin):
    entries, approval = solana_native.approve(ROOT, source, pin)
    directory = local_path(ROOT, 'runs/solana-native/' + pin)
    build = json.loads(bounded_read(directory / 'build.json', 8192))
    pins, _ = solana_native.pinned_profile(ROOT)
    binary = bounded_read(directory / 'program', 128 << 20)
    if (build['manifest_sha256'] != pin or build['source'] != source or build['build_inputs'] != pins
            or build['profile_sha256'] != solana_native.PROFILE_PIN
            or sha256(binary).hexdigest() != build['binary_sha256']):
        raise Blocked('solana_native_runtime_identity_mismatch')
    (jail / 'bin/program').write_bytes(binary)
    (jail / 'bin/program').chmod(0o555)
    (jail / 'cases.json').write_bytes(entries['cases.json'])
    (jail / 'cases.json').chmod(0o444)
    (jail / 'build.json').write_bytes(encoded(build))
    (jail / 'build.json').chmod(0o444)


if __name__ == '__main__':
    action, argument, *extra = sys.argv[1:]
    if action == 'stage':
        stage(Path(argument), *extra)
    elif action == 'publish':
        publish(Path(argument), *extra)
    elif action == 'runtime':
        runtime(Path(argument), *extra)
    elif action == 'verify':
        pins, _ = solana_native.pinned_profile(ROOT)
        raw = bounded_read(Path(argument), 256 << 10)
        if sha256(raw).hexdigest() != pins['tools/locks/solana-native-linux.json']:
            raise Blocked('solana_native_graph_changed')
        meta = sys.stdin.buffer.read((8 << 20) + 1)
        if len(meta) > 8 << 20:
            raise Blocked('solana_metadata_too_large')
        verify_graph(json.loads(raw), json.loads(meta))
    else:
        raise Blocked('unknown_solana_stage_action')
