"""Draft an Anchor approval manifest from explicitly declared educational workspace members."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import PurePosixPath
import re
import tomllib

from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import anchor_workspace as gate
from foundation import Blocked,bounded_read,local_path


def draft(root, workspace):
    if not gate.ROOT_PATH.fullmatch(workspace):
        raise Blocked("anchor_workspace_approval_path")
    files={}
    total=0

    def read(name):
        nonlocal total
        raw=bounded_read(local_path(root,f"{workspace}/{name}"),65536)
        files[name]=sha256(raw).hexdigest()
        total+=len(raw)
        if len(files)>64 or total>512*1024:
            raise Blocked("anchor_workspace_source_bound")
        return raw

    top=tomllib.loads(read("Cargo.toml").decode())
    config=tomllib.loads(read("Anchor.toml").decode())
    declared=top.get("workspace",{}).get("members",[])
    if (type(declared) is not list or not 1<=len(declared)<=6
            or any(type(path) is not str or not re.fullmatch(r"programs/[a-z][a-z0-9-]{0,40}",path)
                   for path in declared)
            or len(set(declared))!=len(declared)):
        raise Blocked("anchor_workspace_explicit_members_required")
    localnet=config.get("programs",{}).get("localnet",{})
    if type(localnet) is not dict:
        raise Blocked("anchor_workspace_anchor_configuration")
    members={}
    for path in declared:
        program=tomllib.loads(read(f"{path}/Cargo.toml").decode()).get("package",{}).get("name","")
        if type(program) is not str or not gate.MEMBER.fullmatch(program) or program in members:
            raise Blocked("anchor_workspace_member_binding")
        ident=localnet.get(program.replace("-","_"),"")
        if type(ident) is not str or not gate.PROGRAM.fullmatch(ident):
            raise Blocked("anchor_workspace_program_ids")
        members[program]={"path":path,"program_id":ident}
        base=local_path(root,f"{workspace}/{path}/src")
        directories=[base]
        scanned=0
        while directories:
            current=directories.pop()
            for item in current.iterdir():
                scanned+=1
                if scanned>128:
                    raise Blocked("anchor_workspace_source_bound")
                relative=item.relative_to(root).as_posix()
                checked=local_path(root,relative)
                if checked.is_dir():
                    directories.append(checked)
                elif checked.suffix==".rs":
                    name=checked.relative_to(root / PurePosixPath(workspace)).as_posix()
                    if not re.fullmatch(r"[a-zA-Z0-9_/-]+\.rs",name.removeprefix(path+"/src/")):
                        raise Blocked("anchor_workspace_unsupported_file")
                    read(name)
        if f"{path}/src/lib.rs" not in files:
            raise Blocked("anchor_workspace_source_closure")
    if (set(localnet)!={name.replace("-","_") for name in members}
            or len({row["program_id"] for row in members.values()})!=len(members)):
        raise Blocked("anchor_workspace_program_ids")
    return {"schema":1,"workspace":workspace,"members":members,"files":files}


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("workspace")
    args=parser.parse_args()
    print(json.dumps(draft(gate.ROOT,args.workspace),indent=2,sort_keys=True))
