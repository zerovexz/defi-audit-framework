"""Build the input-only observer for the two named educational workspace programs."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import anchor_sbf_runtime as single
from advanced_acceptances import binding
from foundation import Blocked,bounded_read
from package_preparation import encoded
from product_acceptance import put

ROOT=single.ROOT
BASE=ROOT/"research/executable-assurance/cpi-observer"
ROUTER="DJEo3okrdH4EPUXNPNNDxKTqRuHdaZxEhGJRcBA2ydhf"
BOOK="DEKVuWHr2ym1FPGrx53JfSh5Bk5RuWGR8rdmYo7SEJNx"


def stage(jail):
    single.stage_host(jail)
    p=jail/"app/src/main.rs"
    text=p.read_text(encoding="utf-8")
    old="svm.add_program_with_loader(program, &elf, loader).unwrap();"
    if text.count(old)!=1 or text.count(single.PROGRAM_ID)!=1:
        raise Blocked("anchor_workspace_observer_translation")
    text=text.replace(single.PROGRAM_ID,ROUTER)
    text=text.replace(old,old+f"""
        let dependency = unhex(cases["dependency_elf_hex"].as_str().unwrap());
        svm.add_program_with_loader(base58_address("{BOOK}"), &dependency, loader).unwrap();
    """)
    p.write_text(text,encoding="utf-8")


def publish(path):
    data=bounded_read(path,128<<20)
    if data[:6]!=bytes([127,69,76,70,2,1]):
        raise Blocked("anchor_workspace_observer_elf")
    put(BASE/"observer",data)
    files=(*single.token.HOST_INPUTS[:4],"tools/anchor_sbf_runtime.py","tools/anchor_workspace_observer.py",
           "tools/build_anchor_workspace_observer.sh")
    put(BASE/"build.json",encoded({"observer":binding((BASE/"observer").relative_to(ROOT).as_posix()),
                                  "inputs":[binding(name) for name in files]}))
    print(json.dumps({"bytes":len(data),"sha256":sha256(data).hexdigest()}))


if __name__=="__main__":
    action,path=sys.argv[1:]
    if action=="stage-host":
        stage(Path(path))
    elif action=="publish-host":
        publish(Path(path))
    elif action=="verify-host":
        raw=sys.stdin.buffer.read(8*1024*1024+1)
        if len(raw)>8*1024*1024:
            raise Blocked("workspace_observer_graph_limit")
        single.token.verify_graph(json.loads(Path(path).read_bytes()),json.loads(raw))
    else:
        sys.exit(2)
