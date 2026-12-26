"""Observe a loaded SBF ELF; no financial expectations are accessible in this jail."""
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
        sock.settimeout(0.5)
        try:sock.connect(('192.0.2.1',443));denied=False
        except OSError as error:denied=error.errno in (101,113)
    immutable=True
    for name in ('/cases.json','/program.so','/bin/observer','/binding.json'):
        try:
            with Path(name).open('r+b'):immutable=False
        except PermissionError:pass
    scratch=Path('/scratch/check');scratch.write_bytes(b'observer')
    checks={'unprivileged_pid_namespace':os.getpid()==1 and os.getuid()==os.getgid()==65534,
        'no_inherited_environment':not os.environ,'host_paths_hidden':not any(Path(p).exists() for p in (sys.argv[1],'/mnt','/proc','/sys')),
        'immutable_input':immutable,'scratch_writable':scratch.read_bytes()==b'observer','egress_denied':denied,
        'limits':all(resource.getrlimit(kind)==limit for kind,limit in (
            (resource.RLIMIT_CPU,(35,35)),(resource.RLIMIT_AS,(4294967296,4294967296)),
            (resource.RLIMIT_FSIZE,(262144,262144)),(resource.RLIMIT_NOFILE,(64,64))))}
    result={'schema':1,'route':'sbf-elf-litesvm','binding':json.loads(Path('/binding.json').read_bytes()),
        'containment':checks,'status':'blocked'}
    if all(value is True for value in checks.values()):
        start=time.perf_counter()
        with Path('/scratch/out').open('wb') as out,Path('/scratch/err').open('wb') as err:
            try:
                proc=subprocess.run(['/bin/observer','/cases.json','/program.so'],cwd='/scratch',env={},
                    stdin=subprocess.DEVNULL,stdout=out,stderr=err,timeout=40)
                result.update(status='observed' if proc.returncode==0 else 'failed',exit_code=proc.returncode)
            except subprocess.TimeoutExpired:result.update(status='timed_out',exit_code=None)
        result.update(stdout=Path('/scratch/out').read_text(),stderr=Path('/scratch/err').read_text(),
            wall_ms=round((time.perf_counter()-start)*1000,3))
    print(json.dumps(result))


if __name__=='__main__':main()
