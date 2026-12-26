"""Restore the frozen file proxy and cross-compile the two Linux proof fixtures offline."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from foundation import Blocked, ROOT, bounded_read, local_path
import model_scope


PROXY = '810f980099c35511a867164dcc5f00e52c6124f2959b553b39018a09b92a6169'
MODULES = '40d6be7fc31f91004b00e87ddc974111121f9eda4c268f666f64a0a1c4bdcc11'
GO = 'b8cd508a0a7aac883cd750e9e75eb306d219e726bdf1cde29009490729437fbf'
TARGETS = {
    'circom': ('circom-groth16', '6c056d25171b53d289aa505e8f3db105b788ebfbef644defe8eb062e7b41f4f5'),
    'replay': ('circom-replay', '23d2c850ded079ff18e60d95d2439360e73c549b6abb9b08226ed646d733c970'),
}


def restore(proxy):
    raw = bounded_read(local_path(ROOT, 'tools/downloads/circom-bound/go-proxy.tar'), 26 << 20)
    manifest = bounded_read(local_path(ROOT, 'tools/vendor/gnark-notices/modules.json'), 16384)
    if sha256(raw).hexdigest() != PROXY or sha256(manifest).hexdigest() != MODULES:
        raise Blocked('proof_proxy_mismatch')
    modules = {(item['package'], item['version'], item['checksum']) for item in json.loads(manifest)['modules']}
    names = {f'{path}/@v/{version}.{ext}' for path, version, _ in modules for ext in ('mod', 'info', 'zip')}
    with tarfile.open(fileobj=BytesIO(raw), mode='r:') as archive:
        for item in archive:
            if not item.isfile() or item.name not in names:
                raise Blocked('proof_proxy_layout')
            names.remove(item.name)
            path = local_path(proxy, item.name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(item) as stream, path.open('xb') as output:
                output.write(stream.read())
    if names:
        raise Blocked('proof_proxy_incomplete')
    return modules


def build(work):
    go = Path(os.environ['ProgramFiles']) / 'Go/bin/go.exe'
    if sha256(bounded_read(go, 32 << 20)).hexdigest() != GO:
        raise Blocked('proof_toolchain_mismatch')
    proxy = work / 'proxy'
    modules = restore(proxy)
    inputs = model_scope.verification_inputs(ROOT, ['circom-proof'])
    for name, (data, _) in inputs.items():
        path = work / 'app' / Path(name).relative_to('fixtures/proofs')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    env = {k: os.environ[k] for k in ('SystemRoot', 'TEMP', 'TMP', 'USERPROFILE', 'LOCALAPPDATA')}
    env.update(GOENV='off', GOWORK='off', GOAUTH='off', GOTOOLCHAIN='local', GOVCS='*:off',
               GOSUMDB='off', GOPROXY=proxy.as_uri(), GOPATH=str(work / 'gopath'),
               GOCACHE=str(work / 'cache'), GOMODCACHE=str(work / 'mod'), GOMAXPROCS='2',
               GOOS='linux', GOARCH='amd64', CGO_ENABLED='0')

    def run(*args):
        return subprocess.check_output([go, *args], env=env, cwd=work / 'app', timeout=180, text=True)

    run('mod', 'download')
    env['GOPROXY'] = 'off'
    run('mod', 'verify')
    results = {}
    for package, (name, expected) in TARGETS.items():
        path = work / name
        # The assembly includes embed absolute Go module cache paths even with -trimpath.
        run('build', '-tags=purego', '-mod=readonly', '-buildvcs=false', '-trimpath', '-ldflags', '-s -w -buildid=',
            '-o', str(path), './' + package)
        linked = {tuple(line.split()[1:]) for line in run('version', '-m', str(path)).splitlines()
                  if line.startswith('\tdep\t')}
        expected_modules = modules if package == 'circom' else {
            item for item in modules if item[0] in ('github.com/bits-and-blooms/bitset', 'github.com/consensys/gnark-crypto')}
        if linked != expected_modules:
            raise Blocked('proof_linked_modules_mismatch')
        binary = bounded_read(path, 32 << 20)
        if sha256(binary).hexdigest() != expected:
            raise Blocked('proof_build_mismatch')
        results[name] = binary
    for file in ('go.mod', 'go.sum'):
        if (work / 'app' / file).read_bytes() != inputs['fixtures/proofs/' + file][0]:
            raise Blocked('proof_module_lock_changed')
    for name, binary in results.items():
        runtime = local_path(ROOT, 'tools/vault-runtime/' + name)
        if runtime.exists():
            if bounded_read(runtime, 32 << 20) != binary:
                raise Blocked('proof_runtime_mismatch')
        else:
            with runtime.open('xb') as output:
                output.write(binary)
    return {name: sha256(data).hexdigest() for name, data in results.items()}


if __name__ == '__main__':
    # Some bundled generator sources exceed Windows' legacy cleanup path limit.
    with TemporaryDirectory(dir='\\\\?\\' + str(local_path(ROOT, 'runs')), prefix='proof-build-') as temp:
        print(json.dumps(build(Path(temp.removeprefix('\\\\?\\')))))
