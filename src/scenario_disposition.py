"""Assign a separate inapplicable verdict only from a proved scenario guard."""
import re

import coverage_profile
from foundation import Blocked
import scenario_audit
import verification

POLICY=re.compile(r"specifications/coverage/[a-z][a-z0-9-]{0,47}\.scope\.json")


def disposition(audit,plan,policy):
    verification.fields(policy,("schema","assertion_plan","zero_witnesses"))
    if type(policy["schema"]) is not int or policy["schema"]!=1 or type(policy["zero_witnesses"]) is not dict:
        raise Blocked("scenario_disposition_policy_shape")
    rows={row["id"]:row for row in plan["checks"]}
    observations={}
    for outcome in audit["obligations"].values():
        for role in outcome["roles"].values():
            observations.update(role["checks"])
    outcomes={}
    if not policy["zero_witnesses"].keys() <= audit["obligations"].keys():
        raise Blocked("scenario_disposition_unknown_obligation")
    for ident,outcome in audit["obligations"].items():
        raw=outcome["verdict"]
        verdict="incomplete" if raw=="insufficient_evidence" else raw
        witness_status=None
        if ident in policy["zero_witnesses"]:
            name=policy["zero_witnesses"][ident]
            witness=rows.get(name)
            if witness is None or witness["when"] is not None or witness["purpose"]!="assessment":
                raise Blocked("scenario_disposition_invalid_witness")
            assertion=witness["assert"]
            left,right=assertion["left"],assertion["right"]
            if assertion["relation"]!="equal" or set(left)!={"fact"} or set(right)!={"value","unit"} or right["value"]!=0:
                raise Blocked("scenario_disposition_zero_witness_required")
            guard={"relation":"at_most","left":{"value":1,"unit":right["unit"]},"right":left}
            checks={check:status for role in outcome["roles"].values() for check,status in role["checks"].items()}
            if not checks or any(check not in rows or rows[check]["when"]!=guard
                    or rows[check]["package"]!=witness["package"]
                    or rows[check]["requirement"]!=witness["requirement"] for check in checks):
                raise Blocked("scenario_disposition_guard_mismatch")
            witness_status=observations.get(name,"unreviewed_runtime_role")
            if verdict=="incomplete" and witness_status=="satisfied" and set(checks.values())=={"not_applicable"}:
                verdict="inapplicable"
        outcomes[ident]={**outcome,"verdict":verdict,"coverage_verdict":raw,"scope_witness":witness_status}
    return outcomes


def review(root,policy_path,policy_pin,contract_path,contract_pin,profile_path,profile_pin,result_path,result_pin):
    policy=coverage_profile.read_bound(root,policy_path,policy_pin,POLICY,65536)
    contract=coverage_profile.read_bound(root,contract_path,contract_pin,scenario_audit.CONTRACT,65536)
    binding=contract["assertion_plan"]
    if policy["assertion_plan"]!=binding:
        raise Blocked("scenario_disposition_plan_mismatch")
    plan=verification.read_plan(root,binding["path"],binding["sha256"])
    audit=scenario_audit.review(root,contract_path,contract_pin,profile_path,profile_pin,result_path,result_pin)
    return {**audit,"scope_policy":{"path":policy_path,"sha256":policy_pin},
            "obligations":disposition(audit,plan,policy)}
