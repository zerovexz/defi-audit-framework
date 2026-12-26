"""Inspect the verified Token-2022 direct archives and the next required lock edges."""
from collections import Counter
import json
from io import BytesIO
from pathlib import Path
import sys
import tarfile
import tomllib

sys.path.insert(0,str(Path(__file__).resolve().parent))
import token2022_locked_cone as cone
import token2022_source_preflight as preflight
from foundation import Blocked,bounded_read,local_path

ROOT=preflight.ROOT
ANCHOR=preflight.anchor


def payload(row,bundle):
    name=f'{row["name"]}-{row["version"]}.crate'
    choices=[
        f"{ANCHOR.ANCHOR}/registry/{name}",
        f"tools/downloads/local-svm/resolver/{name}",
        f"research/integrated-assessment-v1/solana/spl-token-2022-interface/{name}",
    ]
    for path in choices:
        located=local_path(ROOT,path)
        if located.is_file():
            return bounded_read(located,ANCHOR.MAX_ARCHIVE)
    with bundle.extractfile(name) as stream:
        return stream.read(ANCHOR.MAX_ARCHIVE+1)


def manifest(data,stem):
    with tarfile.open(fileobj=BytesIO(data),mode="r:gz") as archive:
        member=archive.getmember(f"{stem}/Cargo.toml")
        if not member.isfile() or member.size>256<<10:
            raise Blocked("token2022_manifest_layout")
        with archive.extractfile(member) as stream:
            return tomllib.loads(stream.read().decode())


def assess():
    raw=preflight.verified(ROOT,preflight.LOCK,preflight.LOCK_SHA,256<<10)
    packages={(row["name"],row["version"]):row for row in tomllib.loads(raw.decode())["package"]}
    root=packages["spl-token-2022","11.0.0"]
    release=preflight.verified(ROOT,f"{preflight.RELEASE}/spl-token-2022-11.0.0.crate",preflight.ARCHIVE_SHA,4<<20)
    declarations=manifest(release,"spl-token-2022-11.0.0")["dependencies"]
    info=preflight.preflight(True)
    missing={tuple(row) for row in info["missing_entries"]}
    direct={}
    for name,locked in preflight.mandatory_direct(declarations,root):
        if len(locked)!=1:
            raise Blocked("token2022_direct_lock_identity")
        row=cone.dependency_names(" ".join(locked[0]),packages)
        direct[name,row["version"]]=row
    bundle_bytes=preflight.verified(ROOT,ANCHOR.BUNDLE,ANCHOR.BUNDLE_SHA256,64<<20)
    rows=[]
    unresolved=[]
    absent={}
    forms=Counter()
    with tarfile.open(fileobj=BytesIO(bundle_bytes),mode="r:") as bundle:
        for ident,row in sorted(direct.items()):
            if ident in missing:
                raise Blocked("token2022_direct_input_cache_incomplete")
            data=payload(row,bundle)
            audited=ANCHOR.inspect(data,row)
            config=manifest(data,"-".join(ident))
            edges=[]
            locked=[cone.dependency_names(ref,packages) for ref in row.get("dependencies",[])]
            for kind in ("dependencies","build-dependencies"):
                for alias,decl in config.get(kind,{}).items():
                    if isinstance(decl,str):
                        decl={"version":decl}
                    if decl.get("optional",False):
                        forms["optional"]+=1
                        continue
                    name=decl.get("package",alias)
                    candidates=[item for item in locked if item["name"]==name]
                    if len(candidates)!=1:
                        unresolved.append({"parent":list(ident),"kind":kind,"name":name,
                                           "candidate_versions":[item["version"] for item in candidates]})
                        continue
                    choice=candidates[0]
                    target=name,choice["version"]
                    forms[kind]+=1
                    edges.append({"kind":kind,"dependency":list(target),"present":target not in missing})
                    if target in missing:
                        absent[target]={"package":name,"version":target[1],"sha256":choice["checksum"],
                                        "distribution":f"https://static.crates.io/crates/{name}/{name}-{target[1]}.crate"}
            forms["target_sections"]+=len(config.get("target",{}))
            rows.append({**audited,"unconditional_locked_edges":edges})
    return {"schema":1,"lock_sha256":preflight.LOCK_SHA,"direct_manifests":len(rows),
            "declared_proc_macros":sum(item["proc_macro"] is True for item in rows),
            "declared_build_scripts":sum(bool(item["build_script"]) for item in rows),
            "declared_edges":dict(forms),"unresolved_identity_edges":unresolved,
            "missing_next_inputs":[item for _,item in sorted(absent.items())],
            "inputs":rows,"build_executed":False,"network":False,
            "limits":["Manifest inspection and lock matching only.",
                      "No resolution of target tables, optional features, dev graphs or toolchain configuration.",
                      "Archive structure and build script hashes do not constitute permission to execute scripts."]}


if __name__=="__main__":
    print(json.dumps(assess(),sort_keys=True))
