"""Build or reproduce the private Linux Mutmut runtime from the reviewed release wheels."""
from base64 import urlsafe_b64encode
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from foundation import bounded_read, local_path

SOURCE = 'tools/downloads/director-cycle1/mutmut'
LOCK = '251a0db43fad9a26f8ce5a00c22e7afb364499b20cde92e4ef267e7cdf609377'
RELEASES = '6556458564e29ff65f229b89a3b54d6dab8d290ca1fa3a52bb1b62bf4e274aa6'
RUNTIME = 'tools/vault-runtime/mutmut-3.10.0.tar'
RECEIPT = 'tools/locks/mutmut-3.10.0.json'
RECONCILED = {
    'coverage': 'Apache-2.0', 'libcst': 'MIT with PSF and Apache-2.0 portions',
    'setproctitle': 'BSD-3-Clause',
    **dict.fromkeys(('linkify-it-py', 'markdown-it-py', 'mdit-py-plugins', 'mdurl',
                     'pluggy', 'PyYAML', 'rich', 'textual'), 'MIT'),
}


def pinned(name, digest):
    data = bounded_read(local_path(ROOT, SOURCE + '/' + name), 16 << 20)
    if sha256(data).hexdigest() != digest:
        raise ValueError('mutmut_input_digest')
    return data


def assemble():
    wheels = json.loads(pinned('wheel-evidence.json', RELEASES))
    lock = pinned('requirements-linux-cp312.lock', LOCK).decode('ascii').splitlines()
    if (len(wheels) != 19 or lock != [f"{w['name']}=={w['version']} --hash=sha256:{w['sha256']}" for w in wheels]
            or {w['name'] for w in wheels if not w['license_expression']} != RECONCILED.keys()
            or {p.name for p in local_path(ROOT, SOURCE + '/wheelhouse').iterdir()} != {w['filename'] for w in wheels}):
        raise ValueError('mutmut_wheel_set')
    archive = BytesIO()
    packages, native, omitted, seen = [], [], [], set()
    with tarfile.open(fileobj=archive, mode='w', format=tarfile.GNU_FORMAT) as bundle:
        for wheel in wheels:
            notices = {}
            data = pinned('wheelhouse/' + wheel['filename'], wheel['sha256'])
            with ZipFile(BytesIO(data)) as files:
                record_name, = [name for name in files.namelist() if name.endswith('.dist-info/RECORD')]
                rows = list(csv.reader(StringIO(files.read(record_name).decode('utf-8'))))
                records = {name: (digest, size) for name, digest, size in rows}
                if len(rows) != len(records) or records.pop(record_name) != ('', ''):
                    raise ValueError('mutmut_invalid_records')
                for entry in sorted(files.infolist(), key=lambda item: item.filename):
                    if entry.is_dir():
                        continue
                    name = entry.filename
                    path = PurePosixPath(name)
                    if (path.is_absolute() or '..' in path.parts or path.as_posix() != name or '\\' in name
                            or ':' in name or name in seen or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)
                            or '.data/' in name or path.name in ('sitecustomize.py', 'usercustomize.py')):
                        raise ValueError('mutmut_archive_member')
                    seen.add(name)
                    contents = files.read(entry)
                    digest = urlsafe_b64encode(sha256(contents).digest()).rstrip(b'=').decode('ascii')
                    if name != record_name and records.pop(name) != ('sha256=' + digest, str(len(contents))):
                        raise ValueError('mutmut_record_mismatch')
                    if name.endswith('.pth'):
                        omitted.append(name)
                        continue
                    if path.name.startswith(('LICENSE', 'NOTICE', 'AUTHORS')):
                        notices[name] = sha256(contents).hexdigest()
                    if name.endswith('.so'):
                        native.append(name)
                    member = tarfile.TarInfo(name)
                    member.size = len(contents)
                    member.mode = 0o444
                    bundle.addfile(member, BytesIO(contents))
                if records:
                    raise ValueError('mutmut_missing_members')
            if not any(PurePosixPath(name).name.startswith('LICENSE') for name in notices):
                raise ValueError('mutmut_missing_license')
            packages.append(dict(name=wheel['name'], version=wheel['version'], sha256=wheel['sha256'],
                                 license=wheel['license_expression'] or RECONCILED[wheel['name']],
                                 declared_expression=bool(wheel['license_expression']), notices=notices))
    if omitted != ['a1_coverage.pth'] or len(native) != 4:
        raise ValueError('mutmut_unexpected_runtime')
    payload = archive.getvalue()
    record = dict(schema=1, lock_sha256=LOCK, release_manifest_sha256=RELEASES, packages=packages,
                  native=native, omitted=omitted, runtime_sha256=sha256(payload).hexdigest())
    return payload, (json.dumps(record, indent=2, sort_keys=True) + '\n').encode('ascii')


if __name__ == '__main__':
    if len(sys.argv) != 1:
        raise SystemExit(2)
    for target, content in zip((RUNTIME, RECEIPT), assemble(), strict=True):
        path = local_path(ROOT, target)
        if path.exists():
            if bounded_read(path, len(content)) != content:
                raise ValueError('mutmut_replay_disagreement')
        else:
            with path.open('xb') as output:
                output.write(content)
        print(sha256(content).hexdigest(), target)
