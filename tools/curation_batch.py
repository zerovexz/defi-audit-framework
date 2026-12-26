"""Resume reviewed, source-bound defensive curation without running or publishing archive content."""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urldefrag,urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"tools")]
from foundation import Blocked,bounded_read,local_path
from package_gate import unique_fields
from package_preparation import encoded
from product_acceptance import put

BATCH=re.compile(r"research/executable-assurance/history-batch-[0-9]{2}\.json")
DIGEST=re.compile(r"[a-f0-9]{64}")
SOURCE_ID=re.compile(r"[a-f0-9]{20}")
IDENT=re.compile(r"[a-z][a-z0-9-]{1,60}")
REQ=re.compile(r"(?:LOCAL|EXT|SCOPE)-[a-z0-9][a-z0-9-]{1,60}")


def load(path,pin,maximum):
    raw=bounded_read(local_path(ROOT,path),maximum)
    if not DIGEST.fullmatch(pin) or sha256(raw).hexdigest()!=pin:
        raise Blocked("curation_source_pin_changed")
    return raw


def plan(path,pin):
    if not BATCH.fullmatch(path):
        raise Blocked("curation_unapproved_batch_path")
    row=json.loads(load(path,pin,256*1024),object_pairs_hook=unique_fields)
    if row["schema"]!=1 or not 1<=len(row["decisions"])<=64 or not 1<=len(row["review"])<=480:
        raise Blocked("curation_invalid_batch")
    pool=row["source_selection"]
    if not re.fullmatch(r"research/[a-z0-9-]+/history/[a-z0-9-]+\.json",pool["path"]):
        raise Blocked("curation_source_selection_path")
    sources=json.loads(load(pool["path"],pool["sha256"],2<<20),object_pairs_hook=unique_fields)["sources"]
    index={r["id"]:r for r in sources if r["status"]=="retained"}
    ids=[r["source"] for r in row["decisions"]]
    if len(set(ids))!=len(ids) or set(ids)-index.keys():
        raise Blocked("curation_unknown_or_duplicate_source")
    return row,index


def checked(decision,source):
    allowed={"source","incident","title","environment","category","requirement","line","quote",
             "guarantee","assumption","regression","status"}
    if (set(decision)!=allowed or decision["status"]!="accept_defensive_context"
            or not SOURCE_ID.fullmatch(decision["source"]) or source["id"]!=decision["source"]
            or not IDENT.fullmatch(decision["incident"]) or not IDENT.fullmatch(decision["category"])
            or not REQ.fullmatch(decision["requirement"])):
        raise Blocked("curation_decision_schema")
    if any(type(decision[key]) is not str or not re.fullmatch(r"[\x20-\x7e]{1,480}",decision[key])
           or "0x" in decision[key] for key in ("title","environment","guarantee","assumption","regression","quote")):
        raise Blocked("curation_require_defensive_prose")
    if len(decision["quote"].split())>25:
        raise Blocked("curation_quote_bound")
    url=urldefrag(source["final_url"]).url
    parts=urlsplit(url)
    if not parts.hostname or parts.scheme!="https" or parts.username or parts.password:
        raise Blocked("curation_public_source_required")
    evidence=source["text"]
    if evidence["path"]!=f'research/advanced-program/primary/{source["id"]}.txt':
        raise Blocked("curation_retained_text_path")
    lines=load(evidence["path"],evidence["sha256"],1024*1024).decode().splitlines()
    number=decision["line"]
    if type(number) is not int or not 1<=number<=len(lines) or decision["quote"] not in lines[number-1]:
        raise Blocked("curation_unverified_source_context")
    attribution=source.get("attribution","technical_publisher_reported")
    if attribution not in {"technical_publisher_reported","secondary_technical_report","operator_postmortem",
                           "operator_governance_record","operator_statement","operator_technical_reference"}:
        raise Blocked("curation_source_attribution")
    return {**decision,"public_source":{"url":url,"text_sha256":evidence["sha256"],"path":evidence["path"]},
            "source_attribution":attribution,
            "identity_scope":"source_attributed_reporting_only","execution_credit":False}


def run(path,pin,action,limit):
    batch,sources=plan(path,pin)
    folder=ROOT/"research/executable-assurance/curation"/pin
    rows=[]
    written=0
    aliases=defaultdict(set)
    requirement_groups=defaultdict(set)
    for decision in batch["decisions"]:
        source=sources[decision["source"]]
        record=checked(decision,source)
        receipt=folder/(source["id"]+".json")
        payload=encoded(record)
        if receipt.is_file():
            if bounded_read(local_path(ROOT,receipt.relative_to(ROOT)),16384)!=payload:
                raise Blocked("curation_checkpoint_changed")
        elif action=="apply" and written<limit:
            put(receipt,payload)
            written+=1
        else:
            continue
        rows.append(record)
        aliases[record["incident"]].add(record["source"])
        requirement_groups[record["requirement"]].add(record["incident"])
    complete=len(rows)==len(batch["decisions"])
    report={"schema":1,"batch":{"path":path,"sha256":pin},"complete":complete,
            "records":rows,"requirements":{k:sorted(v) for k,v in sorted(requirement_groups.items())},
            "incidents":{k:sorted(v) for k,v in sorted(aliases.items())},
            "verification_credit":0}
    if action=="publish":
        if not complete:
            raise Blocked("curation_batch_incomplete")
        put(folder/"publication.json",encoded(report))
    return {"selected":len(batch["decisions"]),"eligible_retained_sources":len(sources),
            "written":written,"processed":len(rows),"remaining":len(batch["decisions"])-len(rows),
            "requirements":len(requirement_groups),"publication":(folder/"publication.json").relative_to(ROOT).as_posix()
            if action=="publish" else None}


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("status","apply","publish"))
    parser.add_argument("--batch",required=True)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--limit",type=int,choices=range(1,65),default=6)
    args=parser.parse_args()
    print(json.dumps(run(args.batch,args.sha256,args.action,args.limit),sort_keys=True))
