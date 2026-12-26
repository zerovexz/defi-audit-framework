"""Safely extract the publisher-pinned compiler to a new Linux cache; never run install scripts."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]
DEST=Path('/opt/defi-advanced-sbf-1.58')


def digest(path):
    result=sha256()
    with path.open('rb') as source:
        while raw:=source.read(1024*1024):result.update(raw)
    return result.hexdigest()


def main():
    approval=json.loads((ROOT/'research/advanced-program/solana/sbf-download.json').read_bytes())
    archive=ROOT/approval['asset']['path']
    if digest(archive)!=approval['asset']['sha256']:raise ValueError('sbf_archive_changed')
    marker=DEST/'local-closure.json'
    if marker.exists():
        closure=json.loads(marker.read_bytes())
        for path,pin in closure['files'].items():
            if digest(DEST/path)!=pin:raise ValueError('extracted_sbf_toolchain_changed')
    else:
        DEST.mkdir(exist_ok=False)
        with tarfile.open(archive,'r|bz2') as source:
            for member in source:
                source.extract(member,DEST,filter='data')
        files={path.relative_to(DEST).as_posix():digest(path) for path in sorted(DEST.rglob('*')) if path.is_file() and not path.is_symlink()}
        links={path.relative_to(DEST).as_posix():str(path.readlink()) for path in sorted(DEST.rglob('*')) if path.is_symlink()}
        closure={'schema':1,'archive_sha256':approval['asset']['sha256'],'files':files,'links':links,
            'extraction_filter':'Python tarfile data filter','install_scripts_executed':False}
        marker.write_text(json.dumps(closure,indent=2,sort_keys=True)+'\n')
    output=ROOT/'research/advanced-program/solana/sbf-extracted.json'
    record={'schema':1,'linux_cache':str(DEST),'archive_sha256':approval['asset']['sha256'],
        'closure_sha256':digest(marker),'regular_files':len(closure['files']),
        'links':closure['links'],'executables':[name for name in closure['files'] if name.startswith(('rust/bin/','llvm/bin/'))],
        'rust_targets':sorted({Path(name).parts[3] for name in closure['files'] if name.startswith('rust/lib/rustlib/') and len(Path(name).parts)>3}),
        'compiler_execution':'not_performed','licenses':'Compiler/source component licenses and local-only use need separate retained records.'}
    raw=(json.dumps(record,indent=2,sort_keys=True)+'\n').encode()
    if output.exists() and output.read_bytes()!=raw:raise ValueError('sbf_extraction_record_changed')
    output.write_bytes(raw)
    print(json.dumps(record))


if __name__=='__main__':main()
