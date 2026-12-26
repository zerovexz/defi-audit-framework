"""Jail-only native compiler and exact-case recorder. Requires external containment."""
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).absolute().parent))
import native_package as admission

APP = Path('/app')
need = admission.need

class CommandFailure(Exception):
    def __init__(self, phase, record):
        self.record = {'status': 'incomplete', 'phase': phase, 'command': wire(record)}

def execute(argv, cwd, env, stdin=b'', seconds=20, cap=65536, pass_fds=(),uid=65534):
    output = {'stdout': bytearray(), 'stderr': bytearray()}
    status, deadline = 'exited', time.monotonic() + seconds
    with tempfile.TemporaryFile(dir='/scratch') as input_file:
        input_file.write(stdin); input_file.seek(0)
        p = subprocess.Popen(argv, cwd=cwd, env=env, stdin=input_file, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True, pass_fds=pass_fds,user=uid,group=uid,extra_groups=[])
        selector = selectors.DefaultSelector()
        try:
            for name in output: selector.register(getattr(p, name), selectors.EVENT_READ, name)
            while selector.get_map() and status == 'exited':
                remaining = deadline - time.monotonic()
                if remaining <= 0: status = 'timeout'; break
                for key, _ in selector.select(min(remaining, 0.1)):
                    buf = output[key.data]
                    chunk = os.read(key.fileobj.fileno(), min(8192, cap + 1 - len(buf)))
                    if not chunk: selector.unregister(key.fileobj)
                    else: buf.extend(chunk)
                    if len(buf) > cap: status = 'output_limit'; break
            if status == 'exited':
                try: p.wait(timeout=max(0.001, deadline - time.monotonic()))
                except subprocess.TimeoutExpired: status = 'timeout'
        finally:
            try: os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait(timeout=2)
            selector.close(); p.stdout.close(); p.stderr.close()
            # A source process can detach from its process group. The jail has its
            # own PID namespace; remove all remaining processes of its reserved UID.
            for entry in Path('/proc').iterdir():
                if entry.name.isdigit():
                    try:
                        if entry.stat().st_uid==uid:os.kill(int(entry.name),signal.SIGKILL)
                    except (ProcessLookupError,FileNotFoundError):pass
    return {'argv': list(argv), 'stdin': stdin, 'stdout': bytes(output['stdout']), 'stderr': bytes(output['stderr']), 'exit_code': p.returncode, 'status': status, 'output_complete': status == 'exited'}

def wire(record):
    return {(key + '_b64' if isinstance(value, bytes) else key): (base64.b64encode(value).decode('ascii') if isinstance(value, bytes) else value) for key, value in record.items()}

def checked(phase, argv, cwd, env, seconds=25, cap=65536):
    record = execute(argv, cwd, env, seconds=seconds, cap=cap)
    if record['status'] != 'exited' or record['exit_code'] != 0:
        raise CommandFailure(phase, record)
    return record

def json_stream(data):
    text, offset = data.decode('utf-8'), 0
    decoder = json.JSONDecoder(object_pairs_hook=admission.unique, parse_constant=admission.bad_constant)
    while offset < len(text):
        if text[offset].isspace(): offset += 1; continue
        value, offset = decoder.raw_decode(text, offset)
        yield value

def go_closure(data, m, info, cwd):
    used, modules, main = set(), set(), False
    module_files = {module: str(APP / name) for name, module in info['modules'].items()}
    for row in json_stream(data):
        need(isinstance(row, dict) and not row.get('Error') and not row.get('DepsErrors') and not row.get('Incomplete'), 'go_graph_error')
        if row.get('Standard') is True: continue
        module = row.get('Module', {})
        module_name = module.get('Path')
        need(module_name in module_files and module.get('GoMod') == module_files[module_name] and not module.get('Replace'), 'external_go_dependency')
        directory = Path(row['Dir'])
        directory.relative_to(APP)
        modules.add(module_name)
        for key in ('CgoFiles', 'CFiles', 'CXXFiles', 'MFiles', 'HFiles', 'FFiles', 'SFiles', 'SwigFiles', 'SwigCXXFiles', 'SysoFiles', 'EmbedFiles', 'IgnoredGoFiles', 'InvalidGoFiles'):
            need(not row.get(key), 'unsupported_go_input')
        names = row.get('GoFiles', [])
        need(names, 'empty_go_package')
        for name in names:
            need(admission.rel(name).name == name, 'go_graph_filename')
            relative = (directory / name).relative_to(APP).as_posix()
            need(relative in m['files'] and relative.endswith('.go'), 'undeclared_go_input')
            used.add(relative)
        if directory == cwd:
            main = row.get('Name') == 'main' and Path(m['entry']).name in names
    need(main and modules == set(module_files) and used == {name for name in m['files'] if name.endswith('.go')}, 'go_closure_mismatch')
    return sorted(used)

def compile_package(m, info, work, linker):
    env = {'PATH': '/rust/bin:/go/bin', 'HOME': str(work), 'TMPDIR': str(work), 'LANG': 'C.UTF-8', 'RUST_BACKTRACE': '0'}
    binary = work / 'program'
    if m['language'] == 'rust':
        need(linker is not None, 'rust_linker_required')
        linker = admission.safe(Path(linker))
        need(linker.is_file() and os.access(linker, os.X_OK) and linker.stat().st_uid==0
            and not (linker.stat().st_mode&0o022) and not (linker.parent.stat().st_mode&0o022),'untrusted_linker')
        env['PATH'] = str(linker.parent) + ':' + env['PATH']
        version = checked('version', ['/rust/bin/rustc', '--version'], APP, env)
        words = version['stdout'].decode('utf-8').split()
        need(len(words) >= 2 and words[:2] == ['rustc', m['toolchain']], 'rust_version_mismatch')
        depfile = work / 'program.d'
        command = ['/rust/bin/rustc', str(APP / m['entry']), '--edition=2021', '--crate-name', 'admitted', '--crate-type', 'bin', '-C', 'opt-level=0', '-C', 'debuginfo=0', '-C', 'linker=' + str(linker), '--emit=link,dep-info=' + str(depfile), '-o', str(binary)]
        command+=['-C','link-arg=--sysroot=/sysroot']
        build = checked('compile', command, APP, env)
        deps = depfile.read_text(encoding='utf-8').splitlines()[0].partition(': ')[2].split()
        used = set()
        for dependency in deps:
            name = Path(dependency).relative_to(APP).as_posix()
            need(name in m['files'] and name.endswith('.rs'), 'undeclared_rust_input')
            used.add(name)
        need(used == {name for name in m['files'] if name.endswith('.rs')}, 'rust_closure_mismatch')
        closure = sorted(used)
    else:
        need(linker is None, 'unexpected_linker')
        env.update({'GOROOT': '/go', 'GOPATH': str(work / 'gopath'), 'GOCACHE': str(work / 'cache'), 'GOMODCACHE': str(work / 'modules'), 'GOENV': 'off', 'GOTOOLCHAIN': 'local', 'GO111MODULE': 'on', 'GOPROXY': 'off', 'GOSUMDB': 'off', 'GOVCS': '*:off', 'CGO_ENABLED': '0', 'GOFLAGS': '-p=1', 'GOMAXPROCS':'2', 'GOTELEMETRY':'off', 'GOOS': 'linux', 'GOARCH': 'amd64', 'GOAMD64': 'v1'})
        workspace = work / 'go.work'
        module_dirs = sorted({str((APP / name).parent) for name in info['modules']})
        workspace.write_text('go ' + m['toolchain'] + '\nuse (\n' + ''.join('  ' + name + '\n' for name in module_dirs) + ')\n', encoding='utf-8')
        env['GOWORK'] = str(workspace)
        version = checked('version', ['/go/bin/go', 'version'], APP, env)
        need(version['stdout'].decode('utf-8').strip() == 'go version go' + m['toolchain'] + ' linux/amd64', 'go_version_mismatch')
        cwd = (APP / m['entry']).parent
        graph = checked('closure', ['/go/bin/go', 'list', '-deps', '-json', '-mod=readonly', '.'], cwd, env, cap=8388608)
        closure = go_closure(graph['stdout'], m, info, cwd)
        build = checked('compile', ['/go/bin/go', 'build', '-mod=readonly', '-trimpath', '-buildvcs=false', '-o', str(binary), '.'], cwd, env)
    need(binary.is_file() and binary.stat().st_size <= 33554432, 'binary_size')
    return binary.read_bytes(), version, build, closure

def sealed_binary(data):
    fd = os.memfd_create('admitted-native', os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
    try:
        with os.fdopen(os.dup(fd), 'wb') as stream: stream.write(data)
        os.fchmod(fd, 0o555)
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
        os.lseek(fd, 0, os.SEEK_SET)
        return fd
    except BaseException:
        os.close(fd); raise

def run(pin, linker):
    need(sys.platform == 'linux' and os.uname().machine == 'x86_64' and os.getuid() == 0, 'trusted_jail_supervisor_required')
    m, blobs, info, _ = admission.read_package(APP, pin)
    for path in [APP, *(APP / name for name in [admission.MANIFEST, *blobs])]:
        need(path.stat().st_uid == 0 and not (path.stat().st_mode&0o222), 'immutable_app_required')
        for parent in path.parents:
            need(parent.stat().st_uid == 0 and not (parent.stat().st_mode&0o022), 'immutable_parent_required')
    work = Path(tempfile.mkdtemp(prefix='native-', dir='/scratch'))
    os.chown(work,65534,65534)
    data, version, build, closure = compile_package(m, info, work, linker)
    digest, records = hashlib.sha256(data).hexdigest(), []
    fd = sealed_binary(data)
    try:
        for case in info['cases']:
            runtime_work=Path(tempfile.mkdtemp(prefix='observed-',dir='/scratch'));os.chown(runtime_work,65533,65533)
            runtime_env = {'PATH': '/nonexistent', 'HOME': str(runtime_work), 'TMPDIR': str(runtime_work), 'LANG': 'C.UTF-8', 'RUST_BACKTRACE': '0'}
            record = execute(['/proc/self/fd/' + str(fd)], runtime_work, runtime_env, case['stdin'].encode('utf-8'), seconds=2, pass_fds=(fd,),uid=65533)
            matched = record['status'] == 'exited' and record['exit_code'] == case['exit'] and record['stdout'] == case['stdout'].encode('utf-8') and record['stderr'] == case['stderr'].encode('utf-8')
            expected = {'stdout_b64': base64.b64encode(case['stdout'].encode('utf-8')).decode('ascii'), 'stderr_b64': base64.b64encode(case['stderr'].encode('utf-8')).decode('ascii'), 'exit_code': case['exit']}
            records.append(dict(wire(record), id=case['id'], expected=expected, verdict='matched' if matched else 'mismatch', binary_sha256=digest))
    finally:
        os.close(fd)
    return {'schema': 1, 'status': 'completed' if all(r['verdict'] == 'matched' for r in records) else 'case_mismatch', 'manifest_sha256': pin, 'file_sha256': m['files'], 'language': m['language'], 'version': wire(version), 'compile': wire(build), 'source_closure': closure, 'binary_sha256': digest, 'cases': records, 'provider_calls': 0,
        'observer_isolation':{'supervisor_uid':0,'compiler_uid':65534,'runtime_uid':65533,'binary':'sealed_memfd',
            'runtime_uid_process_cleanup':'attempted_uid_sweep; complete between-case descendant removal not established',
            'fresh_case_working_directory':True,'general_adversarial_case_independence':'not_established'}}

if __name__ == '__main__':
    try:
        need(len(sys.argv) in (2, 3), 'arguments')
        result = run(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else None)
    except CommandFailure as error:
        result = error.record
    except (OSError, ValueError, TypeError, KeyError, IndexError, RecursionError, subprocess.SubprocessError):
        result = {'status': 'incomplete', 'code': 'native_entry_rejected'}
    print(json.dumps(result, sort_keys=True))
    sys.exit(0 if result['status'] == 'completed' else 2)
