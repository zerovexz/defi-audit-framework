"""Compile pinned educational no-dependency Rust into SBF inside a separate offline jail."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess


def main():
    source=Path('/app/lib.rs');pin=Path('/app/source.sha256').read_text().strip()
    if sha256(source.read_bytes()).hexdigest()!=pin:raise ValueError('sbf_source_changed')
    env={'PATH':'/sdk/rust/bin:/sdk/llvm/bin','HOME':'/scratch','TMPDIR':'/scratch','LANG':'C.UTF-8'}
    version=subprocess.run(['/sdk/rust/bin/rustc','--version'],env=env,capture_output=True,timeout=10)
    command=['/sdk/rust/bin/rustc','/app/lib.rs','--crate-name','educational_sbf_ledger','--edition=2021',
        '--crate-type','cdylib','--target','sbpfv1-solana-solana','-C','opt-level=2','-C','panic=abort',
        '-C','overflow-checks=yes','-C','linker=/sdk/llvm/bin/ld.lld','-o','/scratch/program.so']
    run=subprocess.run(command,env=env,capture_output=True,timeout=40)
    row={'schema':1,'source_sha256':pin,'target':'sbpfv1-solana-solana',
        'rustc':version.stdout.decode(errors='replace').strip(),'exit_code':run.returncode,
        'stdout':run.stdout.decode(errors='replace'),'stderr':run.stderr.decode(errors='replace'),
        'command':command,'status':'compiled' if run.returncode==0 else 'compile_failed'}
    if run.returncode==0:
        import base64
        raw=Path('/scratch/program.so').read_bytes()
        if len(raw)>1024*1024 or raw[:4]!=b'\x7fELF':raise ValueError('sbf_output_invalid')
        row.update(elf_sha256=sha256(raw).hexdigest(),elf_b64=base64.b64encode(raw).decode())
    print(json.dumps(row))


if __name__=='__main__':main()
