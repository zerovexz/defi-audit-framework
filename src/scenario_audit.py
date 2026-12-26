"""Compare an independently reviewed requirement contract with a runtime coverage profile."""
import re

import coverage_profile
from foundation import Blocked
import verification

CONTRACT = re.compile(r"specifications/coverage/[a-z][a-z0-9-]{0,47}\.contract\.json")


def assess(contract,plan,observations):
    verification.fields(contract,("schema","assertion_plan","obligations"))
    if type(contract["schema"]) is not int or contract["schema"]!=1:
        raise Blocked("scenario_review_contract_schema")
    obligations=contract["obligations"]
    if type(obligations) is not dict or not 1<=len(obligations)<=32:
        raise Blocked("scenario_review_obligation_count")
    known={row["id"]:row for row in plan["checks"]}
    available={}
    for observed in observations["obligations"].values():
        for role in observed["roles"].values():
            available.update(role["checks"])
    statuses={}
    for ident,row in obligations.items():
        verification.fields(row,("requirement","scope","roles"))
        if (not verification.matches(verification.NAME,ident) or not verification.matches(verification.NAME,row["requirement"])
                or not verification.description(row["scope"]) or type(row["roles"]) is not dict
                or not 1<=len(row["roles"])<=12):
            raise Blocked("scenario_review_requirement_shape")
        seen=set()
        for role,checks in row["roles"].items():
            if not verification.matches(verification.NAME,role) or type(checks) is not list or not 1<=len(checks)<=12:
                raise Blocked("scenario_review_role_shape")
            for check in checks:
                if not verification.matches(verification.NAME,check) or check in seen:
                    raise Blocked("scenario_review_ambiguous_role")
                seen.add(check)
                bound=known.get(check)
                if bound and (bound["purpose"]!="assessment" or bound["requirement"]!=row["requirement"]):
                    raise Blocked("scenario_review_wrong_check_scope")
                statuses[check]=("unplanned" if bound is None else available.get(check,"unreviewed_runtime_role"))
    return coverage_profile.grade(obligations,statuses)


def review(root,contract_path,contract_pin,profile_path,profile_pin,result_path,result_pin):
    contract=coverage_profile.read_bound(root,contract_path,contract_pin,CONTRACT,65536)
    profile=coverage_profile.read_bound(root,profile_path,profile_pin,coverage_profile.PROFILE,65536)
    if contract["assertion_plan"]!=profile["assertion_plan"]:
        raise Blocked("scenario_review_plan_mismatch")
    reference=contract["assertion_plan"]
    plan=verification.read_plan(root,reference["path"],reference["sha256"])
    runtime=coverage_profile.review(root,profile_path,profile_pin,result_path,result_pin)
    return {"schema":1,"contract":{"path":contract_path,"sha256":contract_pin},
            "runtime_profile":runtime["profile"],"assessment":runtime["assessment"],"exports":runtime["exports"],
            "obligations":assess(contract,plan,runtime),"network":False,
            "basis":"Independent required roles checked against the exact assertion plan and original runtime replay."}
