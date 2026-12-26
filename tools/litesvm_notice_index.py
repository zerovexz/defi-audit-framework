"""Reconcile every selected crate with retained notice bytes; no network or crate execution."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
from package_gate import unique_fields


GRAPH = 'tools/locks/litesvm-linux.json'
GRAPH_PIN = '0288848cf1c56fc67abda2261b74e137ee882d11032fd455afbd306230fcc196'
INTAKE = 'research/capability-v1/rust-notice-intake.json'
INTAKE_PIN = 'ee01036975d394c126f9f7a9ddcb2c6f0c85b3dae70d6f498ec411d5f081c374'
RETRIEVAL = 'research/capability-v1/rust-notice-retrieval.json'
RETRIEVAL_PIN = '1f3e9221bbc86aa5f30cfe9e0782f435b47cb59e17c71d277227c6950f6f2f80'
BUNDLE = 'tools/downloads/local-svm/linux-crates.tar'
OUTPUT = 'tools/vendor/litesvm-notices/index.json'
VOID_REVISION = 'ab2f4dbb7c95c144ccba2fa8afd11e155aa91133'
VOID_README = 'f85783a6fcf9ecc19edabd710775a88430d9e886f46728bfd7d65cef55ff3e73'
OPEN = {
    'derivation-path': 'The release README declares MIT OR Apache-2.0; the exact revision has no full license text.',
    'percentage': 'The release declares MIT OR Apache-2.0, has no license text or repository URL. The VCS hash alone does not locate an upstream notice.',
    'void': 'The exact 1.0.2 tag README declares MIT and names its author; neither crate nor tag supplies the full permission text.',
    'solana-bls-signatures': 'The declared repository cannot resolve the recorded release revision (HTTP 422); no exact-revision license text retained.',
    'solana-bls12-381-syscall': 'The exact revision contains licenses under curve25519 only; no root or syscall ancestor license covers this path by a recorded notice.',
}


def pinned(root, path, pin, limit):
    raw = bounded_read(local_path(root, path), limit)
    if sha256(raw).hexdigest() != pin:
        raise Blocked('notice_input_digest_mismatch ' + path)
    return raw


def full_permission(raw):
    text = raw.decode('utf-8', errors='strict').lower()
    return ('permission is hereby granted' in text and 'copyright' in text
            and 'the software is provided' in text)


def build(root):
    graph = json.loads(pinned(root, GRAPH, GRAPH_PIN, 256 << 10), object_pairs_hook=unique_fields)
    intake = json.loads(pinned(root, INTAKE, INTAKE_PIN, 128 << 10), object_pairs_hook=unique_fields)
    retrieval = json.loads(pinned(root, RETRIEVAL, RETRIEVAL_PIN, 128 << 10), object_pairs_hook=unique_fields)
    imported = {}
    for row in retrieval:
        if row['status'] != 'retained':
            continue
        expected_url = row['repository'].replace('https://github.com/', 'https://raw.githubusercontent.com/') + '/' + row['revision'] + '/'
        if not row['url'].startswith(expected_url) or row['local_path'] != 'tools/vendor/litesvm-notices/raw/' + row['sha256'] + '.txt':
            raise Blocked('notice_upstream_binding_mismatch')
        raw = pinned(root, row['local_path'], row['sha256'], 128 << 10)
        if len(raw) != row['bytes']:
            raise Blocked('notice_upstream_size_mismatch')
        imported.setdefault((row['repository'], row['revision']), []).append(row)
    missing = {(row['name'], row['version']): row for row in intake}
    expected_missing = {(row['name'], row['version']) for row in graph['packages'] if not row['notices']}
    if missing.keys() != expected_missing:
        raise Blocked('notice_intake_crate_set_mismatch')
    bundle = pinned(root, BUNDLE, graph['source_bundle_sha256'], 32 << 20)
    records = []
    with tarfile.open(fileobj=BytesIO(bundle), mode='r:') as archives:
        expected_members = {row['name'] + '-' + row['version'] + '.crate' for row in graph['packages']}
        if set(archives.getnames()) != expected_members or len(archives.getmembers()) != len(expected_members):
            raise Blocked('notice_bundle_crate_set_mismatch')
        for row in graph['packages']:
            stem = row['name'] + '-' + row['version']
            raw = archives.extractfile(stem + '.crate').read()
            if sha256(raw).hexdigest() != row['checksum']:
                raise Blocked('notice_crate_digest_mismatch')
            with tarfile.open(fileobj=BytesIO(raw), mode='r:gz') as crate:
                members = {}
                for member in crate:
                    path = PurePosixPath(member.name)
                    if (not member.isfile() or path.parts[0] != stem or '..' in path.parts
                            or member.name in members or member.size > 32 << 20):
                        raise Blocked('notice_crate_member_mismatch')
                    members[member.name] = member

                def contents(name):
                    member = members[stem + '/' + name]
                    return crate.extractfile(member).read()

                package = tomllib.loads(contents('Cargo.toml').decode())['package']
                if (package['name'], package['version'], package.get('license')) != (row['name'], row['version'], row['license']):
                    raise Blocked('notice_release_metadata_mismatch')
                vcs = json.loads(contents('.cargo_vcs_info.json')) if stem + '/.cargo_vcs_info.json' in members else None
                record = {'name': row['name'], 'version': row['version'], 'crate_sha256': row['checksum'],
                          'declared_license': row['license'], 'repository': package.get('repository'),
                          'vcs': vcs, 'bundled_notices': [], 'upstream_notices': [], 'embedded_notices': []}
                for name, digest in row['notices'].items():
                    text = contents(name)
                    if sha256(text).hexdigest() != digest:
                        raise Blocked('notice_bundled_digest_mismatch')
                    record['bundled_notices'].append({'member': stem + '/' + name, 'sha256': digest, 'bytes': len(text)})
                if row['notices']:
                    record['status'] = 'bundled_notice_files'
                else:
                    original = missing[row['name'], row['version']]
                    if (original['crate_sha256'] != row['checksum'] or original['repository'] != package.get('repository')
                            or original['vcs'] != vcs or original['license'] != row['license']):
                        raise Blocked('notice_intake_metadata_mismatch')
                    revision = vcs.get('git', {}).get('sha1') if vcs else None
                    record['upstream_notices'] = imported.get((package.get('repository'), revision), [])
                    for name in ('README.md', 'Readme.md', 'README'):
                        if stem + '/' + name in members and full_permission(contents(name)):
                            data = contents(name)
                            record['embedded_notices'].append({'member': stem + '/' + name,
                                                               'sha256': sha256(data).hexdigest(), 'bytes': len(data)})
                    if record['embedded_notices']:
                        record['status'] = 'bundled_embedded_permission'
                    elif record['upstream_notices']:
                        record['status'] = 'exact_revision_notice_retained'
                    else:
                        record.update(status='unresolved_notice_text', missing=OPEN[row['name']])
                    if row['name'] == 'void':
                        path = 'tools/vendor/litesvm-notices/raw/' + VOID_README + '.txt'
                        pinned(root, path, VOID_README, 8192)
                        record['supplemental_declaration'] = {'revision': VOID_REVISION, 'local_path': path,
                            'sha256': VOID_README, 'url': 'https://raw.githubusercontent.com/reem/rust-void/' + VOID_REVISION + '/README.md'}
                records.append(record)
    counts = Counter(row['status'] for row in records)
    return {'schema': 1, 'graph_sha256': GRAPH_PIN, 'bundle_sha256': graph['source_bundle_sha256'],
            'intake_sha256': INTAKE_PIN, 'retrieval_sha256': RETRIEVAL_PIN,
            'selected_crates': len(records), 'status_counts': dict(sorted(counts.items())),
            'remaining': [row['name'] + '@' + row['version'] for row in records if row['status'] == 'unresolved_notice_text'],
            'redistribution_qualified': False,
            'limitations': ['This index verifies retained notice material and provenance, not legal sufficiency for redistribution.',
                            'Upstream NOTICE obligations, binary linking terms, resolver-only crates and toolchain/runtime distributions need separate review.',
                            'License texts from sibling subdirectories or newer revisions are not attributed to an unrelated crate.'],
            'crates': records}


def publish(root, result):
    path = local_path(root, OUTPUT)
    raw = json.dumps(result, indent=2, sort_keys=True).encode() + b'\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise Blocked('notice_index_changed')
    else:
        with path.open('xb') as stream:
            stream.write(raw)
    return sha256(raw).hexdigest()


if __name__ == '__main__':
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    try:
        result = build(ROOT)
        if args.publish:
            result['published_index_sha256'] = publish(ROOT, result)
        print(json.dumps({key: value for key, value in result.items() if key != 'crates'}, sort_keys=True))
    except (Blocked, OSError, ValueError, KeyError, TypeError, tarfile.TarError) as exc:
        print(json.dumps({'status': 'blocked', 'code': str(exc) if isinstance(exc, Blocked) else 'notice_index_unavailable'}))
        sys.exit(2)
