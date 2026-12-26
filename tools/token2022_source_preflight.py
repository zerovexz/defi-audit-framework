"""Measure exact Token-2022 release dependencies already present in approved local caches."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
import tomllib

sys.path.insert(0,str(Path(__file__).resolve().parent))
import anchor_locked_sources as anchor
from litesvm_preflight import ROOT,verified
from foundation import Blocked,bounded_read,local_path

RELEASE="research/integrated-assessment-v1/solana/spl-token-2022"
LOCK=f"{RELEASE}/upstream/Cargo.lock"
LOCK_SHA="6441ff65eb9daac6dd9703882c0d73af1f1346e394ef5bd5b10e1e78009e42ea"
ARCHIVE_SHA="2f0e045d23300c8c9f57e52fa7a1103a20a707cc02080db929c2ff09044aa06a"


def mandatory_direct(declarations,root):
    direct=[]
    for alias,config in declarations.items():
        if isinstance(config,str):
            config={"version":config}
        if config.get("optional",False):
            continue
        name=config.get("package",alias)
        locked=[row.split() for row in root.get("dependencies",[]) if row.split()[0]==name]
        direct.append((name,locked))
    return direct


def preflight(build_inputs=False):
    raw=verified(ROOT,LOCK,LOCK_SHA,256*1024)
    crate=verified(ROOT,f"{RELEASE}/spl-token-2022-11.0.0.crate",ARCHIVE_SHA,4<<20)
    with tarfile.open(fileobj=BytesIO(crate),mode="r:gz") as archive:
        lock=archive.getmember("spl-token-2022-11.0.0/Cargo.lock")
        if not lock.isfile() or lock.size!=len(raw):
            raise Blocked("token2022_release_lock_layout")
        with archive.extractfile(lock) as stream:
            if stream.read()!=raw:
                raise Blocked("token2022_extracted_lock_mismatch")
        manifest=archive.getmember("spl-token-2022-11.0.0/Cargo.toml")
        if not manifest.isfile() or manifest.size>65536:
            raise Blocked("token2022_release_manifest_layout")
        with archive.extractfile(manifest) as stream:
            config=tomllib.loads(stream.read().decode())
    rows=tomllib.loads(raw.decode())["package"]
    if [(r["name"],r["version"]) for r in rows if "source" not in r]!=[("spl-token-2022","11.0.0")]:
        raise Blocked("token2022_release_root")
    bundle=verified(ROOT,anchor.BUNDLE,anchor.BUNDLE_SHA256,64<<20)
    count=0
    missing=[]
    with tarfile.open(fileobj=BytesIO(bundle),mode="r:") as local:
        included=set(local.getnames())
        for row in rows:
            if "source" not in row:
                continue
            if row["source"]!=anchor.REGISTRY:
                raise Blocked("token2022_release_source")
            name=f'{row["name"]}-{row["version"]}.crate'
            paths=(f"{anchor.ANCHOR}/registry/{name}",f"tools/downloads/local-svm/resolver/{name}")
            if build_inputs and name=="spl-token-2022-interface-3.0.0.crate":
                paths+=(f"research/integrated-assessment-v1/solana/spl-token-2022-interface/{name}",)
            path=next((x for x in paths if local_path(ROOT,x).is_file()),None)
            if path:
                archive=bounded_read(local_path(ROOT,path),16<<20)
            elif name in included:
                with local.extractfile(name) as stream:
                    archive=stream.read((16<<20)+1)
            else:
                missing.append([row["name"],row["version"]])
                continue
            if len(archive)>16<<20 or sha256(archive).hexdigest()!=row["checksum"]:
                raise Blocked("token2022_release_cache_checksum")
            count+=1
    result={"schema":1,"release":"spl-token-2022/11.0.0","release_lock_sha256":LOCK_SHA,
            "release_registry_entries":len(rows)-1,"present_verified":count,"missing_entries":missing,
            "qualification":"metadata_only","selected_target_graph":None,
            "limits":["The upstream lock includes other targets and features.",
                      "No build script ran. The source-to-ELF equivalence has not been measured."]}
    if build_inputs:
        root=next(row for row in rows if "source" not in row)
        registry={(row["name"],row["version"]) for row in rows if "source" in row}
        direct=set()
        for name,locked in mandatory_direct(config["dependencies"],root):
            versions={key for key in registry if key[0]==name}
            if len(locked)!=1:
                raise Blocked("token2022_direct_dependency_unresolved")
            if len(locked[0])>1:
                versions={key for key in versions if key[1]==locked[0][1]}
            if len(versions)!=1:
                raise Blocked("token2022_direct_dependency_version_unresolved")
            direct.update(versions)
        result["declared_build_inputs"]={
            "default_features":config.get("features",{}).get("default",[]),
            "root_build_script":config["package"].get("build"),
            "required_direct_count":len(direct),
            "missing_required_direct":sorted(direct & {tuple(row) for row in missing}),
            "scope":"Non-optional unconditional root dependencies only. Transitive and target selection pending.",
        }
    return result



if __name__=="__main__":
    from argparse import ArgumentParser

    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--build-inputs",action="store_true")
    args=parser.parse_args()
    print(json.dumps(preflight(args.build_inputs),sort_keys=True))
