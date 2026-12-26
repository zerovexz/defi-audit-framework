"""Input-only process driver inside the offline jail; expected values are never staged."""
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time


def child(arguments):
    command = ['/bin/python3.12', '-I', '-S', '-B', '/app/durable_settlement.py', '--database', '/scratch/settlement.sqlite3']
    started = time.perf_counter()
    result = subprocess.run(command + arguments, stdin=subprocess.DEVNULL, env={}, capture_output=True, timeout=6)
    return {'exit_code': result.returncode, 'stdout': result.stdout.decode(), 'stderr': result.stderr.decode(),
            'wall_ms': round((time.perf_counter()-started)*1000, 3)}


def main():
    with socket.socket() as sock:
        sock.settimeout(.5)
        try:
            sock.connect(('192.0.2.1', 443))
            denied = False
        except OSError as error:
            denied = error.errno in (101, 113)
    immutable = True
    for file in ('/app/durable_settlement.py', '/cases.json', '/binding.json'):
        try:
            with Path(file).open('r+b'):
                immutable = False
        except PermissionError:
            pass
    checks = {'unprivileged_pid_namespace': os.getuid() == os.getgid() == 65534 and os.getpid() == 1,
        'no_inherited_environment': not os.environ, 'egress_denied': denied,
        'immutable_input': immutable, 'host_paths_hidden': not any(Path(p).exists() for p in (sys.argv[1], '/mnt', '/proc', '/sys')),
        'limits': all(resource.getrlimit(k) == v for k, v in (
            (resource.RLIMIT_CPU, (35, 35)), (resource.RLIMIT_AS, (1073741824, 1073741824)),
            (resource.RLIMIT_FSIZE, (16777216, 16777216)), (resource.RLIMIT_NOFILE, (64, 64))))}
    output = {'schema': 1, 'status': 'blocked', 'containment': checks,
              'binding': json.loads(Path('/binding.json').read_bytes())}
    if all(checks.values()):
        cases = json.loads(Path('/cases.json').read_bytes())
        output.update(status='observed', initial=child(['--inspect']), observations=[])
        for step in cases['steps']:
            before = child(['--inspect'])
            arguments = ['--request', json.dumps(step['request'], separators=(',', ':'))]
            first = child(arguments + (['--crash-at', step['crash_at']] if step.get('crash_at') else []))
            recovered = child(['--inspect'])
            retry = child(arguments) if step.get('retry') else None
            output['observations'].append({'id': step['id'], 'before': before, 'first': first,
                'recovered': recovered, 'retry': retry, 'after': child(['--inspect'])})
    print(json.dumps(output))


if __name__ == '__main__':
    main()
