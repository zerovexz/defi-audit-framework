"""Reconcile reviewed obligations across pinned, locally admitted assessment results."""
from collections import Counter
import re

import complete_state
import coverage_profile
import defensive_catalog
from foundation import Blocked
import spec_library
import verification
from verification_sources import ROUTES
import workflow_evidence

PORTFOLIO = re.compile(r"evaluation/portfolios/[a-z][a-z0-9-]{0,47}\.json")
APPROVAL = re.compile(r"runs/integrated-assessments/[a-f0-9]{64}/approval\.json")


def replay(root, binding):
    verification.fields(binding,("path","sha256"))
    result=coverage_profile.read_bound(root,binding["path"],binding["sha256"],coverage_profile.RESULT,4<<20)
    ident=coverage_profile.RESULT.fullmatch(binding["path"])[1]
    if result["schema"]!=1 or result["approval_sha256"]!=ident:
        raise Blocked("portfolio_assessment_identity")
    workflow=result["workflow"]
    plan_ref=workflow["assertion_plan"]
    plan=verification.read_plan(root,plan_ref["path"],plan_ref["sha256"])
    if (plan["schema"]!=2 or set(workflow["packages"])!=set(plan["packages"])
            or any(ROUTES[pack["route"]][1]!="implementation" for pack in plan["packages"].values())):
        raise Blocked("portfolio_implementation_plan_required")
    stored={}
    for item in result["exports"]:
        verification.fields(item,("path","sha256"))
        evidence=coverage_profile.read_bound(root,item["path"],item["sha256"],coverage_profile.EXPORT,4<<20)
        job=coverage_profile.EXPORT.fullmatch(item["path"])[1]
        if job in stored or job!=evidence["id"]:
            raise Blocked("portfolio_export_identity")
        stored[job]=evidence
    jobs={}
    for alias, item in workflow["packages"].items():
        job=item["job"]
        package=plan["packages"][alias]
        if job not in stored or item["route"]!=package["route"]:
            raise Blocked("portfolio_export_route")
        workflow_evidence.checked(stored[job],package,
                                   expected_digest=item["evidence_sha256"],root=root)
        jobs[alias]=job
    if len(set(jobs.values()))!=len(jobs) or set(jobs.values())!=set(stored):
        raise Blocked("portfolio_export_set")
    typed=verification.evaluate(plan,jobs,stored.__getitem__)
    return result,plan,typed,stored


def approved(root, result, plan, binding):
    verification.fields(binding,("path","sha256"))
    approval=coverage_profile.read_bound(root,binding["path"],binding["sha256"],APPROVAL,4<<20)
    ident=result["approval_sha256"]
    if (binding["path"]!=f"runs/integrated-assessments/{ident}/approval.json"
            or approval["approval_sha256"]!=ident or approval["status"]!="ready_for_review"
            or verification.assessment_digest({k:v for k,v in approval.items() if k!="approval_sha256"})!=ident):
        raise Blocked("portfolio_approval_identity")
    draft=approval["preparation"]["assertion_draft"]
    def boundaries(assignment):
        return {alias:{key:value for key,value in package.items() if key!="input_sha256"}
                for alias,package in assignment["packages"].items()}
    if draft["checks"]!=plan["checks"] or boundaries(draft)!=boundaries(plan):
        raise Blocked("portfolio_approval_assertion_scope")
    return approval


def trace(root, plan, approval, stored, typed):
    if any(row["purpose"]=="recorder_control" and row["status"]!="satisfied" for row in typed["checks"]):
        return {"verdict":"incomplete","basis":"An original recorder control is unsatisfied."}
    reference=approval["complete_state_reference"]
    if reference is None or len(stored)!=1 or {p["route"] for p in plan["packages"].values()}!={"solidity"}:
        return {"verdict":"incomplete","basis":"This result has no admitted single-package complete state route."}
    evidence,=stored.values()
    candidates=[tool for tool in evidence["artifact"]["observation"]["tools"]
                if tool["tool"]=="forge-package" and tool["status"]=="completed"]
    if len(candidates)!=1:
        return {"verdict":"incomplete","basis":"A completed raw Forge replay is required."}
    expected=complete_state.read(root,reference["path"],reference["sha256"])
    try:
        grade=complete_state.grade(candidates[0],expected)
    except Blocked:
        return {"verdict":"incomplete","basis":"The approved recorder did not supply a complete comparable trace."}
    return {"verdict":{"matched":"verified","source_discrepancy":"discrepancy"}[grade["status"]],
            "basis":"Complete comparison uses the same Forge execution as the typed checks.",
            "reference":reference,"actions":grade["actions"],
            "first_difference":grade["differences"][0] if grade["differences"] else None}


def roles(obligations, plan, typed, requirements):
    checks={row["id"]:row for row in plan["checks"]}
    observations=coverage_profile.measurement_statuses(typed["checks"])
    if type(obligations) is not dict or not 1<=len(obligations)<=32:
        raise Blocked("portfolio_obligation_count")
    evaluated={}
    for name,row in obligations.items():
        verification.fields(row,("kind","requirement","scope","checks"))
        kind=row["kind"]
        names=row["checks"]
        if (not verification.matches(verification.NAME,name) or row["requirement"] not in requirements
                or not verification.description(row["scope"]) or kind not in ("typed","trace","unsupported")
                or type(names) is not list or len(names)>32
                or any(not verification.matches(verification.NAME,check) for check in names)
                or len(names)!=len(set(names)) or bool(names)!=(kind=="typed")
                or kind=="trace" and row["requirement"]!="composition-accounting"):
            raise Blocked("portfolio_obligation_invalid")
        measured={}
        for check in names:
            bound=checks.get(check)
            if bound and (bound["purpose"]!="assessment" or bound["requirement"]!=row["requirement"]):
                raise Blocked("portfolio_wrong_obligation_check_binding")
            measured[check]=observations.get(check,"unplanned" if bound is None else "unverified")
        if kind=="typed":
            if "violated" in measured.values():
                verdict="discrepancy"
            elif set(measured.values())=={"satisfied"}:
                verdict="verified"
            else:
                verdict="incomplete"
        else:
            verdict="unsupported" if kind=="unsupported" else "incomplete"
        evaluated[name]={"kind":kind,"requirement":row["requirement"],"scope":row["scope"],
                         "verdict":verdict,"checks":measured}
    return evaluated


def assess(root, path, digest):
    document=coverage_profile.read_bound(root,path,digest,PORTFOLIO,256<<10)
    verification.fields(document,("schema","description","packages"))
    if (type(document["schema"]) is not int or document["schema"]!=1
            or not verification.description(document["description"]) or type(document["packages"]) is not dict
            or not 1<=len(document["packages"])<=16):
        raise Blocked("portfolio_document_schema")
    requirements={r["id"] for r in spec_library.latest(root)["requirements"]}
    requirements.update(r["id"] for r in defensive_catalog.gaps(root)["gaps"])
    outputs={}
    totals=Counter()
    for name, row in document["packages"].items():
        verification.fields(row,("assessment","approval","obligations"))
        if not verification.matches(verification.NAME,name):
            raise Blocked("portfolio_package_name")
        result,plan,typed,stored=replay(root,row["assessment"])
        approval=approved(root,result,plan,row["approval"])
        outcomes=roles(row["obligations"],plan,typed,requirements)
        if any(outcome["kind"]=="trace" for outcome in outcomes.values()):
            graded=trace(root,plan,approval,stored,typed)
            for outcome in outcomes.values():
                if outcome["kind"]=="trace":
                    outcome.update(graded)
        exercised={check for outcome in outcomes.values() for check in outcome["checks"]}
        unassigned=[{"id":check["id"],"status":check["status"]} for check in typed["checks"]
                    if check["id"] not in exercised and check["purpose"]=="assessment"]
        primary=sorted({ROUTES[pack["route"]][0] for pack in plan["packages"].values()})
        observed=sorted({tool["tool"] for evidence in stored.values()
                         for tool in (evidence["artifact"].get("observation") or {}).get("tools",[])
                         if tool["status"]=="completed"})
        outputs[name]={"assessment":row["assessment"],"exports":result["exports"],
                       "routes":sorted({pack["route"] for pack in plan["packages"].values()}),
                       "source_engines":primary,"completed_tool_records":observed,
                       "typed_check_status_counts":dict(Counter(check["status"] for check in typed["checks"])),
                       "assessments_without_an_assigned_role":unassigned,
                       "obligations":outcomes,"original_unassessed":result["unassessed"]}
        totals.update(item["verdict"] for item in outcomes.values())
    return {"schema":1,"portfolio":{"path":path,"sha256":digest},"packages":outputs,
            "obligation_status_counts":dict(totals),"network":False,"jobs_submitted":0,
            "basis":"Reviewed named obligations replayed against original locally admitted evidence.",
            "limits":["Counts describe declared obligations and may share the same original run.",
                      "This read-only report provides no inference of whole-package security."]}
