"""Inspect the previously staged second Token-2022 manifest tranche without execution."""
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
import tomllib

sys.path.insert(0,str(Path(__file__).resolve().parent))
import token2022_direct_manifest_review as direct
import token2022_source_preflight as preflight
from foundation import Blocked

TRANCHE="4f4f78960b005f129822a38ea972bacbc4b3653de7b8fac012268cbd2e26b034"
SOURCE=f"research/practical-assessment/token2022-next-ingress-{TRANCHE}.json"


def inspect():
    report=preflight.verified(preflight.ROOT,SOURCE,TRANCHE,256<<10)
    archived=json.loads(report)
    if archived["lock_sha256"]!=preflight.LOCK_SHA or archived["build_executed"] is not False:
        raise Blocked("reviewed_token2022_tranche_changed")
    lock=preflight.verified(preflight.ROOT,preflight.LOCK,preflight.LOCK_SHA,256<<10)
    rows={(row["name"],row["version"]):row for row in tomllib.loads(lock.decode())["package"]}
    bundle=preflight.verified(preflight.ROOT,direct.ANCHOR.BUNDLE,direct.ANCHOR.BUNDLE_SHA256,64<<20)
    inspected=[]
    with tarfile.open(fileobj=BytesIO(bundle),mode="r:") as cache:
        for record in archived["records"]:
            row=rows[record["package"],record["version"]]
            if (row["checksum"]!=record["sha256"] or row["source"]!=direct.ANCHOR.REGISTRY
                    or record["status"]!="retained_checksum_verified"):
                raise Blocked("reviewed_token2022_input_changed")
            raw=direct.payload(row,cache)
            inspected.append(direct.ANCHOR.inspect(raw,row))
    return {"schema":1,"tranche":{"path":SOURCE,"sha256":TRANCHE},"reviewed":len(inspected),
            "build_scripts":sum(bool(row["build_script"]) for row in inspected),
            "proc_macros":sum(row["proc_macro"] is True for row in inspected),
            "records":inspected,"selected_sbf_graph":None,"build_executed":False,"network":False}


if __name__=="__main__":
    print(json.dumps(inspect(),sort_keys=True))
