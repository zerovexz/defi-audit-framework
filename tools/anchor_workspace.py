"""Prepare an explicitly approved local Anchor workspace for the existing frozen SDK jail."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tomllib

sys.path.insert(0,str(Path(__file__).resolve().parent))
import anchor_sbf_stage as single
from foundation import Blocked,bounded_read,local_path
from package_gate import unique_fields

ROOT = single.ROOT
TARGET = single.TARGET
MEMBER = re.compile(r"[a-z][a-z0-9-]{0,40}")
PROGRAM = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")
ROOT_PATH = re.compile(r"(?:fixtures|assessments)/[a-z][a-z0-9_-]{1,63}")
PIN = re.compile(r"[a-f0-9]{64}")


def inputs(manifest,pin):
    if not PIN.fullmatch(pin) or not re.fullmatch(ROOT_PATH.pattern+r"/workspace-approval\.json",manifest):
        raise Blocked("anchor_workspace_approval_path")
    raw=bounded_read(local_path(ROOT,manifest),65536)
    if sha256(raw).hexdigest()!=pin:
        raise Blocked("anchor_workspace_approval_changed")
    approved=json.loads(raw,object_pairs_hook=unique_fields)
    if set(approved)!={"schema","workspace","members","files"} or approved["schema"]!=1:
        raise Blocked("anchor_workspace_approval_schema")
    root=approved["workspace"]
    if root!=manifest.removesuffix("/workspace-approval.json"):
        raise Blocked("anchor_workspace_root_changed")
    members=approved["members"]
    if type(members) is not dict or not 1<=len(members)<=6:
        raise Blocked("anchor_workspace_members")
    names={}
    for name,row in members.items():
        if (not MEMBER.fullmatch(name) or set(row)!={"path","program_id"}
                or not re.fullmatch(r"programs/[a-z][a-z0-9-]{0,40}",row["path"])
                or not PROGRAM.fullmatch(row["program_id"]) or row["path"] in names):
            raise Blocked("anchor_workspace_member_binding")
        names[row["path"]]=name
    if len({item["program_id"] for item in members.values()})!=len(members):
        raise Blocked("anchor_workspace_program_ids")
    files=approved["files"]
    required={"Anchor.toml","Cargo.toml"}|{f"{path}/{leaf}" for path in names for leaf in ("Cargo.toml","src/lib.rs")}
    if type(files) is not dict or not required<=files.keys() or len(files)>64:
        raise Blocked("anchor_workspace_source_closure")
    data={}
    for file,digest in files.items():
        if file not in required and not any(file.startswith(path+"/src/") and
                re.fullmatch(r"[a-zA-Z0-9_/-]+\.rs",file.removeprefix(path+"/src/")) for path in names):
            raise Blocked("anchor_workspace_unsupported_file")
        data[file]=single.verified(ROOT,f"{root}/{file}",digest,65536)
    if sum(map(len,data.values()))>512*1024:
        raise Blocked("anchor_workspace_source_bound")
    top=tomllib.loads(data["Cargo.toml"].decode())
    workspace=top.get("workspace",{})
    if (set(top)-{"workspace","profile"} or set(workspace)-{"members","resolver"}
            or sorted(workspace["members"])!=sorted(names) or workspace.get("resolver")!="2"):
        raise Blocked("anchor_workspace_cargo_configuration")
    if set(top.get("profile",{}))-{"release"} or top.get("profile",{}).get("release",{}).get("overflow-checks") is not True:
        raise Blocked("anchor_workspace_release_profile")
    config=tomllib.loads(data["Anchor.toml"].decode())
    if config!={"programs":{"localnet":{name.replace("-","_"):row["program_id"] for name,row in members.items()}}}:
        raise Blocked("anchor_workspace_anchor_configuration")
    for path,name in names.items():
        manifest_data=tomllib.loads(data[f"{path}/Cargo.toml"].decode())
        package=manifest_data["package"]
        if (set(manifest_data)-{"package","lib","features","dependencies"}
                or set(package)!={"name","version","edition","build"}
                or package["name"]!=name or package["edition"]!="2021" or package["build"] is not False
                or not re.fullmatch(r"\d+\.\d+\.\d+",package["version"])
                or manifest_data.get("lib")!={"crate-type":["cdylib","lib"]}
                or f'declare_id!("{members[name]["program_id"]}")' not in data[f"{path}/src/lib.rs"].decode()):
            raise Blocked("anchor_workspace_package_configuration")
        deps=manifest_data["dependencies"]
        if deps.get("anchor-lang")!={"path":"../../../anchor-lang-0.32.1","default-features":False}:
            raise Blocked("anchor_workspace_approved_anchor_required")
        for dep,config in deps.items():
            if dep=="anchor-lang":
                continue
            if (dep not in members or dep==name or config!={"path":f'../{PurePosixPath(members[dep]["path"]).name}',
                                                            "features":["cpi"]}):
                raise Blocked("anchor_workspace_local_cpi_dependency_required")
    return approved,data


def checked_lock(raw,approved,data):
    if len(raw)>256*1024:
        raise Blocked("anchor_workspace_lock_limit")
    original=tomllib.loads(single.anchor.sources.pinned(single.anchor.sources.LOCK,single.anchor.sources.LOCK_SHA256).decode())
    known={(x["name"],x["version"],x.get("source"),x.get("checksum")) for x in original["package"]}
    members={(name,tomllib.loads(data[f'{row["path"]}/Cargo.toml'].decode())["package"]["version"],None,None)
             for name,row in approved["members"].items()}
    keys=[(x["name"],x["version"],x.get("source"),x.get("checksum")) for x in tomllib.loads(raw.decode())["package"]]
    if len(set(keys))!=len(keys) or not members<=set(keys)<=known|members:
        raise Blocked("anchor_workspace_locked_dependency_outside_release")
    return raw


def stage(jail,approved,data,lock):
    single.stage(jail)
    app=jail/"app"
    (app/"src/lib.rs").unlink()
    (app/"src").rmdir()
    for path,raw in data.items():
        target=app/path
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(raw)
    if lock=="draft":
        raw=single.anchor.sources.pinned(single.anchor.sources.LOCK,single.anchor.sources.LOCK_SHA256)
    else:
        if not re.fullmatch(r"research/[a-z0-9-]{1,48}/[a-z0-9-]{1,48}\.lock",lock):
            raise Blocked("anchor_workspace_lock_path")
        raw=checked_lock(bounded_read(local_path(ROOT,lock),256*1024),approved,data)
    (app/"Cargo.lock").write_bytes(raw)


def review(approved,data,pin,lock,expected):
    raw=sys.stdin.buffer.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:
        raise Blocked("anchor_workspace_metadata_limit")
    metadata=json.loads(raw)
    host=json.loads(single.verified(ROOT,"research/offline-batch/anchor-host-graph.json",
                                  "0b60b3c1b02a7b8897d5a3f0800bf0127a57faeecc8f89c077047d6b325bd383",2<<20))
    reviewed={(p["name"],p["version"]):set(p["targets"]) for p in host["graph"]}
    allowed_locals={f'/app/{row["path"]}/Cargo.toml':name for name,row in approved["members"].items()}
    allowed_locals["/anchor-lang-0.32.1/Cargo.toml"]="anchor-lang"
    found=set()
    for row in metadata["packages"]:
        targets={kind for target in row["targets"] for kind in target["kind"]}
        if (targets&{"proc-macro","custom-build"})-reviewed.get((row["name"],row["version"]),set()):
            raise Blocked("anchor_workspace_unreviewed_build_target")
        if row["source"] is None:
            if allowed_locals.get(row["manifest_path"])!=row["name"]:
                raise Blocked("anchor_workspace_unapproved_local_package")
            found.add(row["manifest_path"])
        elif row["source"]!=single.anchor.sources.REGISTRY or not row["manifest_path"].startswith("/vendor/"):
            raise Blocked("anchor_workspace_unapproved_registries")
    if found!=allowed_locals.keys():
        raise Blocked("anchor_workspace_metadata_member_set")
    code=("tools/anchor_workspace.py","tools/run_anchor_workspace.sh","tools/anchor_sbf_stage.py","tools/anchor_isolated_stage.py")
    report={"schema":1,"target":TARGET,"manifest_sha256":pin,"packages":len(metadata["packages"]),
            "metadata_sha256":sha256(raw).hexdigest(),
            "lock_sha256":sha256(checked_lock(bounded_read(local_path(ROOT,lock),256*1024),approved,data)).hexdigest(),
            "reviewed_tools":{name:sha256((ROOT/name).read_bytes()).hexdigest() for name in code},
            "members":approved["members"]}
    digest=sha256(json.dumps(report,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if expected and expected!=digest:
        raise Blocked("anchor_workspace_build_approval_changed")
    print(json.dumps({**report,"review_sha256":digest},sort_keys=True))


def artifact(jail,approved,name):
    if name not in approved["members"]:
        raise Blocked("anchor_workspace_unknown_artifact")
    cargo_path=f'/app/{approved["members"][name]["path"]}/Cargo.toml'
    raw=sys.stdin.buffer.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:
        raise Blocked("anchor_workspace_build_message_limit")
    files=[]
    complete=False
    for line in raw.splitlines():
        row=json.loads(line)
        if row["reason"]=="compiler-message" and row["message"].get("rendered"):
            print(row["message"]["rendered"],end="",file=sys.stderr)
        if row["reason"]=="compiler-artifact" and row["manifest_path"]==cargo_path:
            files.extend(v for v in row["filenames"] if v.endswith(".so"))
        if row["reason"]=="build-finished":
            complete=row["success"] is True
    if not complete or len(files)!=1 or not files[0].startswith(f"/scratch/target/{TARGET}/release/"):
        raise Blocked("anchor_workspace_missing_member_binary")
    result=bounded_read(local_path(jail,files[0].lstrip("/")),1024*1024)
    if result[:6]!=b"\x7fELF\x02\x01" or int.from_bytes(result[18:20],"little")!=263:
        raise Blocked("anchor_workspace_invalid_elf")
    print(json.dumps({"name":name,"program_id":approved["members"][name]["program_id"],
                      "sha256":sha256(result).hexdigest(),"bytes":len(result),"base64":b64encode(result).decode()}))


if __name__=="__main__":
    action,manifest,pin,*args=sys.argv[1:]
    approved,data=inputs(manifest,pin)
    if action=="preview":
        print(json.dumps(approved,sort_keys=True))
    elif action=="stage":
        stage(Path(args[0]),approved,data,args[1])
    elif action=="lock":
        sys.stdout.buffer.write(checked_lock(bounded_read(Path(args[0]),256*1024),approved,data))
    elif action=="review":
        review(approved,data,pin,args[0],args[1])
    elif action=="members":
        print(*sorted(approved["members"]),sep="\n")
    elif action=="artifact":
        artifact(Path(args[0]),approved,args[1])
    else:
        sys.exit(2)
