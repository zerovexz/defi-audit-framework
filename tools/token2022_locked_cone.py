"""Inventory the conservative, locked Token-2022 dependency cone without executing Cargo."""
import json
from pathlib import Path
import sys
import tomllib

sys.path.insert(0,str(Path(__file__).resolve().parent))
import token2022_source_preflight as preflight
from foundation import Blocked

REGISTRY = preflight.anchor.REGISTRY


def dependency_names(identifier, packages):
    parts = identifier.split()
    matches = [item for key,item in packages.items() if key[0]==parts[0]]
    if len(parts) > 1:
        matches = [item for item in matches if item["version"]==parts[1]]
    if len(parts) > 2:
        matches = [item for item in matches if item.get("source")==parts[2].removeprefix("(").removesuffix(")")]
    if len(matches) != 1:
        raise Blocked("token2022_locked_dependency_identity")
    return matches[0]


def report():
    rows = tomllib.loads(preflight.verified(preflight.ROOT,preflight.LOCK,preflight.LOCK_SHA,256*1024).decode())["package"]
    info=preflight.preflight(True)
    packages={(row["name"],row["version"]):row for row in rows}
    missing={tuple(row) for row in info["missing_entries"]}
    direct_missing={tuple(row) for row in info["declared_build_inputs"]["missing_required_direct"]}
    root=packages["spl-token-2022","11.0.0"]
    # The lock has no dependency kind on edges. Starting from the root lock references
    # safely includes development and platform-specific dependencies in this screening.
    pending=list(root.get("dependencies",[]))
    reached=set()
    while pending:
        row=dependency_names(pending.pop(),packages)
        identity=(row["name"],row["version"])
        if identity not in reached:
            if row.get("source")!=REGISTRY:
                raise Blocked("token2022_unapproved_source_in_locked_cone")
            reached.add(identity)
            pending.extend(row.get("dependencies",[]))
    if not direct_missing<=reached:
        raise Blocked("token2022_required_input_outside_locked_cone")
    shortlist=[]
    for name,version in sorted(direct_missing):
        row=packages[name,version]
        shortlist.append({"package":name,"version":version,"sha256":row["checksum"],
                          "distribution":f"https://static.crates.io/crates/{name}/{name}-{version}.crate"})
    return {"schema":1,"lock_sha256":preflight.LOCK_SHA,"source_preflight":info["qualification"],
            "locked_cone":{"registry_entries":len(reached),"verified_local":len(reached-missing),
                           "missing":len(reached&missing),"outside_cone":len(rows)-1-len(reached)},
            "next_required_inputs":shortlist,"compiled":False,"network":False,
            "limits":["Cargo.lock edges do not distinguish development, target-conditional or feature-specific inputs.",
                      "This dependency cone is an upper bound and does not qualify the selected SBF closure.",
                      "No archive was retrieved and no build script was executed."]}


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True))
