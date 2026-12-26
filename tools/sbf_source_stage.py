"""Pin the reviewed source and verify the extracted SDK closure before isolated SBF compilation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src')]
from foundation import bounded_read,local_path,Blocked


def digest(path):
    result=sha256()
    with path.open('rb') as stream:
        while raw:=stream.read(1024*1024):result.update(raw)
    return result.hexdigest()


def stage(source,pin,target):
    if not source.startswith('assessments/advanced-sbf-'):raise Blocked('sbf_source_scope')
    raw=bounded_read(local_path(ROOT,source),32768)
    if sha256(raw).hexdigest()!=pin:raise Blocked('sbf_source_pin_changed')
    record=json.loads((ROOT/'research/advanced-program/solana/sbf-extracted.json').read_bytes())
    sdk=Path(record['linux_cache']);closure_path=sdk/'local-closure.json'
    if digest(closure_path)!=record['closure_sha256']:raise Blocked('sbf_sdk_closure_changed')
    closure=json.loads(closure_path.read_bytes())
    for relative,pin in closure['files'].items():
        if digest(sdk/relative)!=pin:raise Blocked('sbf_sdk_file_changed')
    for relative,link in closure['links'].items():
        if str((sdk/relative).readlink())!=link:raise Blocked('sbf_sdk_link_changed')
    (target/'lib.rs').write_bytes(raw);(target/'source.sha256').write_text(sha256(raw).hexdigest())


if __name__=='__main__':stage(sys.argv[1],sys.argv[2],Path(sys.argv[3]))
