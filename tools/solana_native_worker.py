"""Measure the admitted native builtin; financial and account expectations live outside this worker."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time


def containment(canary):
    with socket.socket() as sock:
        sock.settimeout(0.5)
        try:
            sock.connect(('192.0.2.1',443))
            denied = False
        except OSError as error:
            denied = error.errno in (101,113)
    try:
        with Path('/cases.json').open('r+b'):
            immutable = False
    except PermissionError:
        immutable = True
    scratch = Path('/scratch/canary')
    scratch.write_bytes(b'local-observer')
    return {'unprivileged_pid_namespace': os.getpid() == 1 and os.getuid() == os.getgid() == 65534,
        'no_inherited_environment': not os.environ,
        'host_paths_hidden': not any(Path(p).exists() for p in (canary,'/mnt','/sys','/proc')),
        'immutable_input': immutable, 'scratch_writable': scratch.read_bytes() == b'local-observer',
        'egress_denied': denied,
        'limits': resource.getrlimit(resource.RLIMIT_CPU) == (10,10)
            and resource.getrlimit(resource.RLIMIT_AS) == (4294967296,4294967296)
            and resource.getrlimit(resource.RLIMIT_FSIZE) == (262144,262144)
            and resource.getrlimit(resource.RLIMIT_NOFILE) == (64,64)}


def main():
    checks = containment(sys.argv[1])
    build = json.loads(Path('/build.json').read_bytes())
    result = {'schema': 1, 'route': 'native-builtin-educational', 'build': build, 'containment': checks,
        'cases_sha256': sha256(Path('/cases.json').read_bytes()).hexdigest(), 'status': 'blocked'}
    if all(value is True for value in checks.values()):
        started = time.perf_counter()
        with Path('/scratch/stdout').open('wb') as out, Path('/scratch/stderr').open('wb') as err:
            try:
                proc = subprocess.run(['/bin/program','/cases.json'], cwd='/scratch', env={},
                    stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=12)
                result.update(status='observed' if proc.returncode == 0 else 'failed', exit_code=proc.returncode)
            except subprocess.TimeoutExpired:
                result.update(status='timed_out', exit_code=None)
        result.update(stdout=Path('/scratch/stdout').read_text(), stderr=Path('/scratch/stderr').read_text(),
            wall_ms=round((time.perf_counter()-started)*1000,3), timeout_seconds=12)
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
