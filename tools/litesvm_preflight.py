"""Verify the two pinned Solana release inputs without invoking Cargo or Rust code."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path


DOWNLOADS = 'tools/downloads/local-svm/'
RELEASES = {
    'litesvm': ('0.15.2', 'f959134a3232f13a9c38786c49aa0778cb96b5b8559b8429aaef5cc5415f4d18',
                '2c4534aed9b9aa76641af6bee6a1fcefb0b946be', 'crates/litesvm',
                'c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4'),
    'solana-system-program': (
        '4.1.2', '64154747d8e97a2ac1869e7633b9d5b8cac01d1ca99cf05f5910eb4b5718fbbc',
        '182084b82aae88b1b0731540f63bf7416f27773a', 'programs/system',
        '048838ecab23173fe6db9b3a4f5d9e2f5480b8692dfca556fed4aa039ca06bc8'),
}
UPSTREAM_LOCK = 'ab6381e6961d21bb0ce1d0ad1831a7a0a9ffd6d2e9c715150c58c2ac750a9154'
REGISTRY = 'registry+https://github.com/rust-lang/crates.io-index'
GRAPH_SHA = '0288848cf1c56fc67abda2261b74e137ee882d11032fd455afbd306230fcc196'
NATIVE_SHA = 'ba3855423c1a1e28e9cb6e102b22ad08336f1a25d8443ac70d394cd1fd8461f1'
HOST_SHA = 'd65a15b10cf497d212d68617f847600fd86485b9885498bf8bec63fcde37f826'
MAIN_SHA = '146debfe52a623ea9c7bb882f743e00d67285f68567c44304e19df986d55524d'
FIXTURE = 'fixtures/litesvm-system-transfer/'


def verified(root, name, digest, limit):
    data = bounded_read(local_path(root, name), limit)
    if sha256(data).hexdigest() != digest:
        raise Blocked('litesvm_input_changed')
    return data


def pinned(root, name, digest, limit):
    return verified(root, DOWNLOADS + name, digest, limit)


def materialize(payload, stem, checksum, vendor):
    # Only regular files from this release can enter its read-only source directory.
    folder = vendor / stem
    folder.mkdir()
    checksums = {}
    with tarfile.open(fileobj=BytesIO(payload), mode='r:gz') as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if (not member.isfile() or path.parts[:1] != (stem,) or len(path.parts) < 2
                    or '..' in path.parts or path.as_posix() != member.name or '\\' in member.name
                    or member.size > 32 << 20):
                raise Blocked('litesvm_invalid_crate_member')
            relative = path.relative_to(stem)
            dest = folder / relative
            dest.parent.mkdir(exist_ok=True, parents=True)
            with archive.extractfile(member) as source, dest.open('xb') as output:
                data = source.read()
                output.write(data)
            checksums[str(relative)] = sha256(data).hexdigest()
    with (folder / '.cargo-checksum.json').open('x') as output:
        json.dump({'files': checksums, 'package': checksum}, output, sort_keys=True)


def closure(root, upstream, jail):
    graph_bytes = verified(root, 'tools/locks/litesvm-linux.json', GRAPH_SHA, 256 << 10)
    graph = json.loads(graph_bytes)
    lock = verified(root, FIXTURE + 'Cargo.lock', graph['lock_sha256'], 256 << 10)
    manifest = verified(root, FIXTURE + 'Cargo.toml', graph['manifest_sha256'], 4096)
    main = verified(root, FIXTURE + 'src/main.rs', MAIN_SHA, 8192)
    native = json.loads(verified(root, 'tools/locks/litesvm-native.json', NATIVE_SHA, 16384))
    hosts = verified(root, 'tools/locks/litesvm-host.sha256', HOST_SHA, 4096)
    if jail:
        for name, data in [('app/Cargo.toml', manifest), ('app/Cargo.lock', lock), ('app/src/main.rs', main),
                           ('graph.json', graph_bytes), ('host.sha256', hosts)]:
            (jail / name).write_bytes(data)
    for row in native:
        data = pinned(root, 'native/' + row['file'], row['sha256'], row['size'])
        if jail:
            (jail / 'archives' / row['file']).write_bytes(data)
    approved = {(r['name'], r['version']): r['checksum'] for r in upstream}
    approved['litesvm', RELEASES['litesvm'][0]] = RELEASES['litesvm'][1]
    packages = tomllib.loads(lock.decode())['package']
    selected = {r['name'] + '-' + r['version']: r for r in graph['packages']}
    bundled = pinned(root, 'linux-crates.tar', graph['source_bundle_sha256'], 32 << 20)
    extras = 0
    with tarfile.open(fileobj=BytesIO(bundled), mode='r:') as archive:
        if sorted(archive.getnames()) != sorted(stem + '.crate' for stem in selected):
            raise Blocked('litesvm_crate_set_changed')
        for row in packages:
            if 'source' not in row:
                if row['name'] != 'local-system-transfer':
                    raise Blocked('litesvm_unapproved_local_crate')
                continue
            key = row['name'], row['version']
            stem = '-'.join(key)
            digest = row['checksum']
            if row['source'] != REGISTRY or approved.get(key) != digest:
                raise Blocked('litesvm_unapproved_release')
            if stem in selected:
                with archive.extractfile(stem + '.crate') as file:
                    payload = file.read()
                if selected[stem]['checksum'] != digest or sha256(payload).hexdigest() != digest:
                    raise Blocked('litesvm_crate_mismatch')
            else:
                extras += 1
                payload = pinned(root, 'resolver/' + stem + '.crate', digest, 16 << 20)
            if jail:
                materialize(payload, stem, digest, jail / 'vendor')
    if len(packages) != graph['locked_entries'] or len(selected) + extras + 1 != len(packages):
        raise Blocked('litesvm_incomplete_graph')
    return {'target': graph['target'], 'dependencies': len(selected), 'resolver_only': extras,
            'graph_sha256': GRAPH_SHA, 'lock_sha256': graph['lock_sha256'], 'source_sha256': MAIN_SHA,
            'build_scripts': sum('custom-build' in r['targets'] for r in selected.values()),
            'proc_macros': sum('proc-macro' in r['targets'] for r in selected.values()),
            'without_bundled_notices': sum(not r['notices'] for r in selected.values())}


def inspect(root, jail=None):
    releases = {}
    for name, (version, digest, revision, source_path, notice) in RELEASES.items():
        stem = f'{name}-{version}'
        payload = pinned(root, stem + '.crate', digest, 1 << 20)
        pinned(root, stem + '-LICENSE', notice, 16384)
        with tarfile.open(fileobj=BytesIO(payload), mode='r:gz') as archive:
            members = {}
            for member in archive:
                path = PurePosixPath(member.name)
                if (not member.isfile() or path.parts[:1] != (stem,) or '..' in path.parts
                        or len(path.parts) < 2 or path.as_posix() != member.name or '\\' in member.name
                        or member.name in members):
                    raise Blocked('litesvm_archive_layout_changed')
                members[member.name] = member

            def contents(relative, limit):
                member = members[f'{stem}/{relative}']
                if member.size > limit:
                    raise Blocked('litesvm_archive_member_too_large')
                with archive.extractfile(member) as stream:
                    return stream.read(limit + 1)

            manifest = tomllib.loads(contents('Cargo.toml', 16384).decode('utf-8'))
            package = manifest['package']
            vcs = json.loads(contents('.cargo_vcs_info.json', 1024))
            if ((package['name'], package['version'], package['license']) != (name, version, 'Apache-2.0')
                    or package.get('build') is not False or vcs != {'git': {'sha1': revision}, 'path_in_vcs': source_path}):
                raise Blocked('litesvm_release_metadata_changed')
            objects = {member.removeprefix(stem + '/'): sha256(contents(member.removeprefix(stem + '/'), 1 << 20)).hexdigest()
                       for member in sorted(members) if member.endswith('.so')}
            releases[name] = {'version': version, 'crate_sha256': digest, 'source_revision': revision,
                              'minimum_rust': package.get('rust-version'), 'license': package['license'],
                              'notice_sha256': notice, 'build_script': package['build'], 'bundled_objects': objects}
            if name == 'litesvm':
                if manifest.get('features', {}).get('default') != []:
                    raise Blocked('litesvm_default_features_changed')
                lock_bytes = contents('Cargo.lock', 256 << 10)
    if sha256(lock_bytes).hexdigest() != UPSTREAM_LOCK:
        raise Blocked('litesvm_upstream_lock_changed')
    lock = tomllib.loads(lock_bytes.decode('utf-8'))
    if lock['version'] != 4:
        raise Blocked('litesvm_upstream_lock_version_changed')
    packages = lock['package']
    registry = [row for row in packages if row.get('source') == REGISTRY]
    local = [(row['name'], row['version']) for row in packages if 'source' not in row]
    system_version, system_digest, *_ = RELEASES['solana-system-program']
    system = [(row['version'], row['checksum']) for row in registry if row['name'] == 'solana-system-program']
    if (len(packages) != 439 or len(registry) != 438 or local != [('litesvm', RELEASES['litesvm'][0])]
            or any(re.fullmatch('[a-f0-9]{64}', row['checksum']) is None for row in registry)
            or system != [(system_version, system_digest)]):
        raise Blocked('litesvm_upstream_lock_scope_changed')
    return {'schema': 1, 'status': 'source_preflight_verified', 'releases': releases,
            'upstream_lock_sha256': UPSTREAM_LOCK, 'upstream_registry_packages': len(registry),
            'selected_target_graph': closure(root, registry, jail), 'runtime': 'not_assessed_by_source_preflight'}


if __name__ == '__main__':
    DiagnosticParser(description=__doc__).parse_args()
    try:
        print(json.dumps(inspect(ROOT), sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError):
        print('{"status":"blocked","code":"litesvm_preflight_unavailable"}')
        sys.exit(2)
