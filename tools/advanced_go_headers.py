"""Restore missing compiler assembly headers from the already qualified Go release."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from product_acceptance import put
from package_preparation import encoded

BASE=ROOT/'tools/downloads/advanced-native'
PIN='174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91'
RECORD=ROOT/'research/advanced-program/native/go-headers.json'


def prepare():
    path=BASE/'go1.27.5.linux-amd64.tar.gz';url='https://go.dev/dl/go1.27.5.linux-amd64.tar.gz'
    if not path.exists():
        BASE.mkdir(parents=True,exist_ok=True)
        with urllib.request.urlopen(url,timeout=60) as source,path.open('xb') as destination:
            total=0
            while chunk:=source.read(1<<20):
                total+=len(chunk)
                if total>128<<20:raise Blocked('go_download_limit')
                destination.write(chunk)
    if sha256(path.read_bytes()).hexdigest()!=PIN:raise Blocked('go_archive_pin_mismatch')
    files={}
    with tarfile.open(path,'r:gz') as archive:
        for member in archive.getmembers():
            if member.name.startswith('go/pkg/include/') and member.name.endswith('.h'):
                if not member.isfile() or not 0<member.size<=32768 or Path(member.name).name not in ('asm_amd64.h','asm_ppc64x.h','asm_riscv64.h','funcdata.h','textflag.h'):
                    raise Blocked('unexpected_go_header')
                raw=archive.extractfile(member).read();relative='tools/downloads/advanced-native/include/'+Path(member.name).name
                put(ROOT/relative,raw);files[relative]=sha256(raw).hexdigest()
        for name in ('go/LICENSE','go/PATENTS'):
            put(BASE/Path(name).name,archive.extractfile(name).read())
    if not any(name.endswith('/textflag.h') for name in files):raise Blocked('missing_go_textflag')
    row={'schema':1,'version':'1.27.5','publisher_url':url,'archive_sha256':PIN,
        'prior_provenance':'docs/PHASE19_RUNBOOK.md:79','files':files,'executed':False}
    put(RECORD,encoded(row));return row


def stage(jail):
    row=json.loads(RECORD.read_bytes());target=jail/'go/pkg/include';target.mkdir(parents=True)
    for name,pin in row['files'].items():
        raw=(ROOT/name).read_bytes()
        if sha256(raw).hexdigest()!=pin:raise Blocked('go_header_changed')
        (target/Path(name).name).write_bytes(raw)


if __name__=='__main__':
    if sys.argv[1:]==['prepare']:print(json.dumps(prepare()))
    elif len(sys.argv)==3 and sys.argv[1]=='stage':stage(Path(sys.argv[2]))
    else:raise Blocked('expected_go_headers_action')
