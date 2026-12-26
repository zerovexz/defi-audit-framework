"""Durable, provider-free audit sessions over the existing local assessment pipeline."""
from contextlib import closing
from hashlib import sha256
import json
import os
import re
import sqlite3
from tempfile import NamedTemporaryFile

import assessment_portfolio as portfolio
import auditor_catalog
import coverage_profile
from foundation import Blocked,bounded_read,local_path
import ingestion
import integrated_assessment as app
from package_gate import unique_fields
import package_intake
import package_preparation as prep
import verification
import workflow_advisory

NAME=re.compile(r"[a-z][a-z0-9-]{0,39}")
SCOPE=re.compile(r"specifications/audits/[a-z][a-z0-9-]{0,39}\.json")
OPINION=re.compile(r"research/advisories/[a-z][a-z0-9-]{0,47}\.json")
STATE_REFERENCE=re.compile(r"(?:specifications/coverage|research/[a-z0-9-]+(?:/[a-z0-9-]+){0,4})/[a-z0-9-]+\.json")
DOC=re.compile(r"specifications/financial/[a-z0-9-]+\.md")
SUPPLEMENT=re.compile(r"research/[a-z0-9-]+(?:/[a-z0-9-]+){0,4}/[a-z0-9-]+\.(json|txt|md)")
WINDOWS_GUIDE="""Private DeFi audit workspace (local, no API credential required)

  .\\defi-audit.ps1 audit engines
  .\\defi-audit.ps1 audit --help
  .\\defi-audit.ps1 audit status <session>
  .\\defi-audit.ps1 --help

Start with USER_RUNBOOK.md for an approved educational example.
Use AUDITOR_WORKFLOW.md for scoping, preparation, independent review and export.
"""


def folder(identity):
    if not verification.matches(NAME,identity):
        raise Blocked("audit_invalid_session_id")
    return f"runs/private-audits/{identity}"


def binding_path(binding, pattern):
    verification.fields(binding,("path","sha256"))
    if not verification.matches(pattern,binding["path"]) or not verification.matches(verification.DIGEST,binding["sha256"]):
        raise Blocked("audit_invalid_binding")
    return binding["path"]


def read_pin(root,binding,pattern,limit=4<<20):
    path=binding_path(binding,pattern)
    raw=bounded_read(local_path(root,path),limit)
    if sha256(raw).hexdigest()!=binding["sha256"]:
        raise Blocked("audit_bound_input_changed")
    return raw


def read(root,path,limit=4<<20):
    return json.loads(bounded_read(local_path(root,path),limit),object_pairs_hook=unique_fields)


def publish(root,path,value):
    raw=value if isinstance(value,bytes) else prep.encoded(value)
    target=local_path(root,path)
    target.parent.mkdir(parents=True,exist_ok=True)
    # A same-volume hard link publishes a fully written file without replacing a prior receipt.
    with NamedTemporaryFile(dir=target.parent,prefix=".audit-",delete=False) as out:
        temporary=out.name
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    try:
        try:
            os.link(temporary,target)
        except FileExistsError:
            if bounded_read(local_path(root,path),4<<20)!=raw:
                raise Blocked("audit_immutable_receipt_differs")
    finally:
        os.unlink(temporary)
    return {"path":path,"sha256":sha256(raw).hexdigest()}


def scope(root,binding):
    body=json.loads(read_pin(root,binding,SCOPE,65536),object_pairs_hook=unique_fields)
    verification.fields(body,("schema","id","source","authorization","limits","documentation","supplements"))
    if (type(body["schema"]) is not int or body["schema"]!=1 or not verification.matches(NAME,body["id"])
            or not verification.description(body["authorization"])
            or type(body["limits"]) is not list or not 1<=len(body["limits"])<=16
            or any(not verification.description(item) for item in body["limits"])):
        raise Blocked("audit_scope_schema")
    ingestion.repository_path(root,body["source"])
    for key in ("documentation","supplements"):
        if type(body[key]) is not list or len(body[key])>12:
            raise Blocked("audit_scope_attachment_count")
    local_docs=re.compile(re.escape(body["source"])+r"/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.md")
    paths=set()
    for doc in body["documentation"]:
        verification.fields(doc,("path","sha256"))
        pattern=DOC if verification.matches(DOC,doc["path"]) else local_docs
        paths.add(binding_path(doc,pattern))
        read_pin(root,doc,pattern,256<<10)
    if len(paths)!=len(body["documentation"]):
        raise Blocked("audit_duplicate_document")
    for item in body["supplements"]:
        verification.fields(item,("kind","artifact","scope"))
        if item["kind"] not in ("abstract_model","mathematical_reference","static_context") or not verification.description(item["scope"]):
            raise Blocked("audit_supplement_kind")
        read_pin(root,item["artifact"],SUPPLEMENT)
    return body


def start(root,path,digest):
    binding={"path":path,"sha256":digest}
    body=scope(root,binding)
    record={"schema":1,"id":body["id"],"scope":binding,"source":body["source"],
            "review_mode":"direct_local_coding_session","network":False,"provider_calls":0}
    receipt=publish(root,folder(body["id"])+"/session.json",record)
    return {**record,"receipt":receipt,"status":"scoped"}


def session(root,identity):
    path=folder(identity)+"/session.json"
    if not local_path(root,path).is_file():
        raise Blocked("audit_session_not_found")
    saved=read(root,path,65536)
    body=scope(root,saved["scope"])
    if saved["schema"]!=1 or saved["id"]!=identity or body["id"]!=identity or saved["source"]!=body["source"]:
        raise Blocked("audit_session_scope_changed")
    return saved,body


def inventory(root,identity):
    saved,body=session(root,identity)
    return {"schema":1,"session":saved,"authorization":body["authorization"],
            "source_inventory":package_intake.inspect(root,body["source"]),
            "documentation":body["documentation"],"limits":body["limits"],"network":False}


def plan(root,identity,path,digest,state=None,state_pin=None):
    saved,body=session(root,identity)
    recipe=prep.pinned(root,path,digest,prep.PATH)
    if recipe["source"]!=body["source"]:
        raise Blocked("audit_recipe_outside_scope")
    if state is not None and not verification.matches(STATE_REFERENCE,state):
        raise Blocked("audit_state_reference_path")
    preview=app.preview(root,path,digest,state,state_pin)
    approval=preview["approval_sha256"]
    record={"schema":1,"session_scope":saved["scope"],"preview":preview}
    receipt=publish(root,folder(identity)+f"/plans/{approval}.json",record)
    primary={"solidity":("solc","forge"),"vyper":("vyper-admitted",),
             "native-go":("native-admitted",),"native-rust":("native-admitted",),"solana-system":("litesvm",)}
    availability={name:auditor_catalog.engines(root,name)["engines"][name]["status"]
                  for name in primary[preview["preparation"]["route"]]}
    return {"schema":1,"session":identity,"status":preview["status"],"approval_sha256":approval,
            "plan":receipt,"preview":preview,"required_adapter_file_presence":availability,
            "execution_readiness":"requires_verified_isolated_run","network":False}


def selected(root,identity,approval):
    saved,_=session(root,identity)
    if not verification.matches(verification.DIGEST,approval):
        raise Blocked("audit_approval_pin_required")
    path=folder(identity)+f"/plans/{approval}.json"
    if not local_path(root,path).is_file():
        raise Blocked("audit_reviewed_plan_not_found")
    row=read(root,path)
    preview=row["preview"]
    digest=verification.assessment_digest({key:value for key,value in preview.items() if key!="approval_sha256"})
    if (row["schema"]!=1 or row["session_scope"]!=saved["scope"]
            or approval!=preview["approval_sha256"] or approval!=digest
            or preview["preparation"]["recipe"]!=preview["recipe"]):
        raise Blocked("audit_plan_changed")
    return preview


def run(root,identity,approval,queue_only=False):
    preview=selected(root,identity,approval)
    if preview["status"]!="ready_for_review":
        raise Blocked("audit_plan_incompatible")
    recipe=preview["recipe"]
    reference=preview["complete_state_reference"] or {}
    result=app.execute(root,recipe["path"],recipe["sha256"],approval,
                       reference.get("path"),reference.get("sha256"),queue_only=queue_only)
    if "workflow" not in result:
        return {**result,"session":identity,"next":"Use audit run with the same exact approval to resume."}
    artifact=f"runs/integrated-assessments/{approval}/result.json"
    receipt=publish(root,folder(identity)+f"/results/{approval}.json",
                    {"schema":1,"session":identity,"approval_sha256":approval,"result":app.pin(root,artifact)})
    return {"schema":1,"session":identity,"status":"result_recorded","receipt":receipt,
            "engine_workers":result["workflow"]["packages"],"checked_scope":result["workflow"]["conclusion"]["checked_scope_status"],
            "overall":result["workflow"]["conclusion"]["status"],"provider_calls":0,"network":False}


def queued(root,approval):
    path=f"runs/integrated-assessments/{approval}/workflow.json"
    if not local_path(root,path).is_file():
        return None
    marker=read(root,path,65536)
    db=local_path(root,"runs/queue.sqlite3")
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as reader:
        reader.row_factory=sqlite3.Row
        rows=[dict(row) for row in reader.execute(
             """SELECT b.alias,t.id,t.status,t.code,t.attempt
                FROM product_workflow_binding b JOIN task t ON t.id=b.job WHERE b.workflow=? ORDER BY b.alias""",
             (marker["id"],))]
    return {"workflow":marker["id"],"jobs":rows}


def files(root,directory):
    current=local_path(root,directory)
    if not current.is_dir():
        return []
    found=sorted(current.glob("*.json"))
    if len(found)>128:
        raise Blocked("audit_record_limit")
    return [path.stem for path in found if verification.matches(verification.DIGEST,path.stem)]


def status(root,identity,debug=False):
    saved,_=session(root,identity)
    base=folder(identity)
    plans=[]
    for approval in files(root,base+"/plans"):
        preview=selected(root,identity,approval)
        result=f"{base}/results/{approval}.json"
        recorded=local_path(root,result).is_file()
        pending=queued(root,approval)
        if recorded:
            state="result_recorded"
        elif not pending:
            state=preview["status"]
        else:
            codes={row["status"] for row in pending["jobs"]}
            state="running" if "running" in codes else "queued" if "pending" in codes else "resume_to_publish"
        outlook={"approval_sha256":approval,"status":state,"queue":pending}
        if debug:
            outlook.update(plan=f"{base}/plans/{approval}.json",result=result if recorded else None,
                            preparation_issues=preview["preparation"]["issues"])
        plans.append(outlook)
    return {"schema":1,"session":saved,"plans":plans,"report_directory":base+"/reports",
            "next":"Record a reviewed plan, queue with its exact approval, and resume the same approval.",
            "status":"assessments_available" if plans else "scoped","network":False}


def result(root,identity,approval):
    preview=selected(root,identity,approval)
    path=folder(identity)+f"/results/{approval}.json"
    if not local_path(root,path).is_file():
        raise Blocked("audit_result_not_recorded")
    receipt=read(root,path,65536)
    verification.fields(receipt,("schema","session","approval_sha256","result"))
    binding=receipt["result"]
    artifact=f"runs/integrated-assessments/{approval}"
    if (receipt["schema"]!=1 or receipt["session"]!=identity or receipt["approval_sha256"]!=approval
            or binding["path"]!=artifact+"/result.json"):
        raise Blocked("audit_result_identity_changed")
    source=json.loads(read_pin(root,binding,portfolio.coverage_profile.RESULT),object_pairs_hook=unique_fields)
    if source["approval_sha256"]!=approval:
        raise Blocked("audit_result_approval_changed")
    evidence={"status":"unverified","code":"audit_runtime_replay_incomplete"}
    try:
        _,assertions,typed,stored=portfolio.replay(root,binding)
        a=portfolio.approved(root,source,assertions,app.pin(root,artifact+"/approval.json"))
        if a!=preview or typed["checks"]!=source["workflow"]["analysis"]["checks"]:
            raise Blocked("audit_replayed_comparison_changed")
        evidence={"status":"verified_raw_replay","assertions":source["workflow"]["assertion_plan"],
                  "exports":source["exports"],"checks":typed["checks"],"complete_state":None}
        if preview["complete_state_reference"]:
            evidence["complete_state"]=portfolio.trace(root,assertions,preview,stored,typed)
        measurements=coverage_profile.measurement_statuses(typed["checks"])
        evidence["checks"]=[{**row,"effective_status":measurements.get(row["id"],row["status"])}
                            for row in typed["checks"]]
    except (Blocked,OSError,KeyError,TypeError,ValueError) as error:
        code=str(error)
        evidence={"status":"unverified","code":code if isinstance(error,Blocked) and re.fullmatch(r"[a-z0-9_]{1,100}",code)
                  else "audit_runtime_replay_incomplete"}
    return preview,binding,source,evidence


def packet(root,identity,approval):
    saved,body=session(root,identity)
    preview,binding,source,evidence=result(root,identity,approval)
    return {"schema":1,"session":saved,"result":binding,"authorization":body["authorization"],
            "scope_limits":body["limits"],"architecture":preview["architecture"],"source_files":preview["preparation"]["source_digests"],
            "dependency_compatibility":preview["preparation"]["compatibility"],"documentation":body["documentation"],
            "interface":preview["preparation"]["interface"],"requirements":preview["requirements"],
            "methods":preview["methods"],"supplemental_references":[{**row,"verification_credit":0} for row in body["supplements"]],
            "evidence":evidence,"review_facts":workflow_advisory.packet(source["workflow"])["facts"]
               if evidence["status"]=="verified_raw_replay" else {},
            "workflow_assessment_sha256":source["workflow"]["assessment_sha256"],
            "unassessed":source["unassessed"],"network":False,"provider_calls":0}


def review(root,identity,approval,path,pin):
    _,binding,source,evidence=result(root,identity,approval)
    if evidence["status"]!="verified_raw_replay":
        raise Blocked("audit_opinion_requires_verified_evidence")
    opinion={"path":path,"sha256":pin}
    value=json.loads(read_pin(root,opinion,OPINION,65536),object_pairs_hook=unique_fields)
    advisory=workflow_advisory.review(source["workflow"],value)
    row={"schema":1,"session":identity,"approval_sha256":approval,"result":binding,
         "opinion":opinion,"review":advisory}
    receipt=publish(root,folder(identity)+f"/reviews/{approval}/{pin}.json",row)
    return {"status":advisory["status"],"receipt":receipt,"review":advisory,"provider_calls":0}


def history(root,identity,requirements,approval=None,limit=5):
    session(root,identity)
    if not requirements:
        preview=selected(root,identity,approval)
        requirements=[row["id"] for row in preview["requirements"]]
    return auditor_catalog.history(root,requirements,limit)


def report(root,identity,approval):
    saved,body=session(root,identity)
    preview,binding,source,evidence=result(root,identity,approval)
    base=folder(identity)+f"/reviews/{approval}"
    reviews=[]
    if evidence["status"]=="verified_raw_replay":
        for dig in files(root,base):
            row=read(root,base+f"/{dig}.json",256<<10)
            candidate=row["opinion"]
            doc=json.loads(read_pin(root,candidate,OPINION,65536),object_pairs_hook=unique_fields)
            rereview=workflow_advisory.review(source["workflow"],doc)
            if (row["session"]!=identity or row["approval_sha256"]!=approval or row["result"]!=binding
                    or candidate["sha256"]!=dig or row["review"]!=rereview):
                raise Blocked("audit_review_receipt_changed")
            reviews.append(rereview)
    good=evidence["status"]=="verified_raw_replay"
    workflow=source["workflow"]
    recorded=workflow["conclusion"]
    rows=evidence.get("checks",[])
    discrepancies=[row["id"] for row in rows if row["effective_status"]=="violated" and row["purpose"]=="assessment"]
    gaps=[row["id"] for row in rows if row["effective_status"] in
          ("incomplete","unsupported","recorder_control_unverified")]
    complete=evidence.get("complete_state")
    status=("incomplete_evidence" if not good else
            "discrepancies_recorded" if discrepancies or (complete or {}).get("verdict")=="discrepancy"
            else "incomplete_checks" if gaps or (complete or {}).get("verdict")=="incomplete"
                or not any(row["purpose"]=="assessment" and row["effective_status"]=="satisfied" for row in rows)
            else "bounded_checks_only")
    return {"schema":1,"session":saved,"approval_sha256":approval,"result":binding,"status":status,
            "authorization":body["authorization"],"scope_limits":body["limits"],"documentation":body["documentation"],
            "supplements":body["supplements"],"architecture":preview["architecture"],"interface":preview["preparation"]["interface"],
            "scope_requirements":preview["requirements"],"recorded_jobs":workflow["packages"],
            "recorded_engine_conclusion":recorded,"validated_evidence":evidence,
            "discrepancies":discrepancies,"incomplete_or_unsupported_checks":gaps,
            "unassessed":list(dict.fromkeys(source["unassessed"]+body["limits"])),"advisory_reviews":reviews,
            "production_assurance":"not_established","provider_calls":0,"network":False}
