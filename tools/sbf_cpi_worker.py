"""Run the pinned pair of SBF ELFs; no mathematical expectations enter this jail."""
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time


def main():
    with socket.socket() as sock:
        sock.settimeout(.5)
        try:
            sock.connect(('192.0.2.1', 443)); denied = False
        except OSError as error:
            denied = error.errno in (101, 113)
    immutable = True
    for file in ('/program.so', '/callee.so', '/cases.json', '/binding.json', '/bin/observer'):
        try:
            with Path(file).open('r+b'):
                immutable = False
        except PermissionError:
            pass
    checks = {'unprivileged_pid_namespace': os.getuid() == os.getgid() == 65534 and os.getpid() == 1,
        'no_inherited_environment': not os.environ, 'egress_denied': denied, 'immutable_input': immutable,
        'host_paths_hidden': not any(Path(p).exists() for p in (sys.argv[1], '/mnt', '/proc', '/sys')),
        'limits': all(resource.getrlimit(k) == v for k, v in ((resource.RLIMIT_CPU, (35, 35)),
            (resource.RLIMIT_AS, (4294967296, 4294967296)), (resource.RLIMIT_FSIZE, (1048576, 1048576)), (resource.RLIMIT_NOFILE, (64, 64))))}
    output = {'schema': 1, 'status': 'blocked', 'containment': checks,
              'binding': json.loads(Path('/binding.json').read_bytes())}
    if all(checks.values()):
        start = time.perf_counter()
        run = subprocess.run(['/bin/observer', '/cases.json', '/program.so', '/callee.so'], env={},
            stdin=subprocess.DEVNULL, capture_output=True, timeout=45)
        output.update(status='observed' if run.returncode == 0 else 'failed', exit_code=run.returncode,
            stdout=run.stdout.decode(), stderr=run.stderr.decode(), wall_ms=round((time.perf_counter()-start)*1000, 3))
    print(json.dumps(output))


if __name__ == '__main__':
    main()
