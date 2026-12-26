"""Observe an explicit token candidate with no expected state inside the jail."""
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time


def main():
    with socket.socket() as connection:
        connection.settimeout(.5)
        try:
            connection.connect(('192.0.2.1', 443))
            denied = False
        except OSError as error:
            denied = error.errno in (101, 113)
    immutable = True
    for path in ('/program.so', '/cases.json', '/binding.json', '/bin/observer'):
        try:
            with Path(path).open('r+b'):
                immutable = False
        except PermissionError:
            pass
    checks = {'unprivileged_pid_namespace': os.getuid() == os.getgid() == 65534 and os.getpid() == 1,
        'no_inherited_environment': not os.environ, 'egress_denied': denied, 'immutable_input': immutable,
        'host_paths_hidden': not any(Path(path).exists() for path in (sys.argv[1], '/mnt', '/proc', '/sys')),
        'limits': all(resource.getrlimit(key) == value for key, value in ((resource.RLIMIT_CPU, (35, 35)),
            (resource.RLIMIT_AS, (4294967296, 4294967296)), (resource.RLIMIT_FSIZE, (1048576, 1048576)),
            (resource.RLIMIT_NOFILE, (64, 64))))}
    output = {'schema': 1, 'status': 'blocked', 'containment': checks,
        'binding': json.loads(Path('/binding.json').read_bytes())}
    if all(checks.values()):
        started = time.perf_counter()
        result = subprocess.run(['/bin/observer', '/cases.json', '/program.so'], env={},
            stdin=subprocess.DEVNULL, capture_output=True, timeout=45)
        output.update(status='observed' if result.returncode == 0 else 'failed', exit_code=result.returncode,
            stdout=result.stdout.decode(), stderr=result.stderr.decode(), wall_ms=round((time.perf_counter() - started) * 1000, 3))
    print(json.dumps(output))


if __name__ == '__main__':
    main()
