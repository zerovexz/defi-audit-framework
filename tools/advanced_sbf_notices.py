"""Retain supplied SDK license texts and immutable closure; do not infer redistribution qualification."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put


def collect():
    if sys.platform!='linux':raise Blocked('sbf_notice_collection_requires_wsl_cache')
    base=ROOT/'research/advanced-program/solana';record=json.loads((base/'sbf-extracted.json').read_bytes())
    sdk=Path(record['linux_cache']);raw=(sdk/'local-closure.json').read_bytes()
    if sha256(raw).hexdigest()!=record['closure_sha256']:raise Blocked('sbf_closure_changed')
    closure=json.loads(raw);put(base/'sdk-closure.json',raw);rows=[]
    for name,pin in closure['files'].items():
        basename=Path(name).name
        if not re.fullmatch(r'(?:LICENSE|LICENCE|COPYING|NOTICE|COPYRIGHT)(?:[._-][A-Za-z0-9._-]+)?',basename,re.I):continue
        path=sdk/name
        if path.is_symlink() or path.stat().st_size>1<<20:raise Blocked('sbf_notice_file_kind')
        content=path.read_bytes()
        if sha256(content).hexdigest()!=pin:raise Blocked('sbf_notice_changed')
        destination=base/'sdk-notices'/name;put(destination,content)
        rows.append({'sdk_path':name,'path':destination.relative_to(ROOT).as_posix(),'sha256':pin,'bytes':len(content)})
    output={'schema':1,'sdk_archive_sha256':record['archive_sha256'],'closure_sha256':record['closure_sha256'],
        'retained_files':rows,'supplied_notice_texts':len(rows),'redistribution_qualified':False,
        'remaining':['Map supplied texts to exact Rust/LLVM/runtime source components and transitive dependencies.',
            'Embedded compiler/source component provenance is not established by a binary archive digest.',
            'Five original LiteSVM dependency notice texts remain separately unresolved.'],
        'scope':'Retained publisher-supplied texts only; no legal sufficiency or complete SDK licensing assertion.'}
    put(base/'sdk-notice-collection.json',encoded(output));return output


if __name__=='__main__':print(json.dumps(collect()))
