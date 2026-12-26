"""Regrade sealed runtime artifacts against explicitly reviewed scenario coverage."""
from hashlib import sha256
import json
import re

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields
import verification
from verification_sources import ROUTES
import workflow_evidence

PROFILE = re.compile(r"specifications/coverage/[a-z][a-z0-9-]{0,47}\.json")
RESULT = re.compile(r"runs/integrated-assessments/([a-f0-9]{64})/result\.json")
EXPORT = re.compile(r"runs/exports/([a-f0-9]{32})\.json")


def read_bound(root, path, pin, pattern, limit):
    if not verification.matches(pattern, path) or not verification.matches(verification.DIGEST, pin):
        raise Blocked("coverage_invalid_file_binding")
    raw = bounded_read(local_path(root, path), limit)
    if sha256(raw).hexdigest() != pin:
        raise Blocked("coverage_bound_bytes_changed")
    return json.loads(raw, object_pairs_hook=unique_fields)


def parse(profile, plan):
    verification.fields(profile, ("schema", "description", "assertion_plan", "obligations"))
    if (type(profile["schema"]) is not int or profile["schema"] != 1
            or not verification.description(profile["description"])):
        raise Blocked("coverage_invalid_profile")
    obligations = profile["obligations"]
    if type(obligations) is not dict or not 1 <= len(obligations) <= 32:
        raise Blocked("coverage_invalid_obligations")
    checks = {row["id"]: row for row in plan["checks"] if row["purpose"] == "assessment"}
    for ident, contract in obligations.items():
        verification.fields(contract, ("requirement", "scope", "roles"))
        roles = contract["roles"]
        if (not verification.matches(verification.NAME, ident) or not verification.description(contract["scope"])
                or type(roles) is not dict or not 1 <= len(roles) <= 12):
            raise Blocked("coverage_invalid_obligation")
        used = set()
        for role, ids in roles.items():
            if (not verification.matches(verification.NAME, role) or type(ids) is not list
                    or not 1 <= len(ids) <= 12):
                raise Blocked("coverage_invalid_role")
            for check in ids:
                if (not verification.matches(verification.NAME, check) or check in used or check not in checks
                        or checks[check]["requirement"] != contract["requirement"]):
                    raise Blocked("coverage_check_not_uniquely_bound")
                used.add(check)
    return obligations


def grade(contracts, statuses):
    """Distinguish a measured contradiction from an unexercised required role."""
    result = {}
    for name, contract in sorted(contracts.items()):
        reports = {}
        for role, checks in sorted(contract["roles"].items()):
            evidence = {check: statuses.get(check, "missing") for check in checks}
            if "violated" in evidence.values():
                verdict = "violated"
            elif all(status == "satisfied" for status in evidence.values()):
                verdict = "witnessed"
            else:
                verdict = "unexercised"
            reports[role] = {"status": verdict, "checks": evidence}
        outcomes = {row["status"] for row in reports.values()}
        if "violated" in outcomes:
            verdict = "violated"
        elif outcomes == {"witnessed"}:
            verdict = "satisfied"
        else:
            verdict = "insufficient_evidence"
        result[name] = {"verdict": verdict, "roles": reports,
                        "requirement": contract["requirement"], "scope": contract["scope"]}
    return result


def measurement_statuses(checks):
    rejected = {row["package"] for row in checks if row["purpose"] == "recorder_control"
                and row["status"] != "satisfied"}
    return {row["id"]: ("recorder_control_unverified" if row["package"] in rejected else row["status"])
            for row in checks if row["purpose"] == "assessment"}


def review(root, profile_path, profile_pin, result_path, result_pin):
    profile = read_bound(root, profile_path, profile_pin, PROFILE, 65536)
    result = read_bound(root, result_path, result_pin, RESULT, 4 << 20)
    match = RESULT.fullmatch(result_path)
    if result["schema"] != 1 or result["approval_sha256"] != match[1]:
        raise Blocked("coverage_artifact_identity_changed")
    workflow = result["workflow"]
    reference = profile["assertion_plan"]
    if reference != workflow["assertion_plan"]:
        raise Blocked("coverage_assertion_plan_changed")
    plan = verification.read_plan(root, reference["path"], reference["sha256"])
    if plan["schema"] != 2 or any(ROUTES[pack["route"]][1] != "implementation"
                                   for pack in plan["packages"].values()):
        raise Blocked("coverage_bound_runtime_plan_required")
    contracts = parse(profile, plan)
    if set(workflow["packages"]) != set(plan["packages"]):
        raise Blocked("coverage_package_set_changed")
    stored = {}
    for binding in result["exports"]:
        verification.fields(binding, ("path", "sha256"))
        report = read_bound(root, binding["path"], binding["sha256"], EXPORT, 4 << 20)
        job = EXPORT.fullmatch(binding["path"])[1]
        if job != report["id"] or job in stored:
            raise Blocked("coverage_export_identity_changed")
        stored[job] = report
    bindings = {}
    for alias, item in workflow["packages"].items():
        job = item["job"]
        if job not in stored or item["route"] != plan["packages"][alias]["route"]:
            raise Blocked("coverage_export_required")
        original = stored[job]
        workflow_evidence.checked(original, plan["packages"][alias], expected_digest=item["evidence_sha256"], root=root)
        bindings[alias] = job
    if set(bindings.values()) != set(stored):
        raise Blocked("coverage_export_set_changed")
    analysis = verification.evaluate(plan, bindings, stored.__getitem__)
    statuses = measurement_statuses(analysis["checks"])
    return {"schema": 1, "profile": {"path": profile_path, "sha256": profile_pin},
            "assessment": {"path": result_path, "sha256": result_pin}, "exports": result["exports"],
            "obligations": grade(contracts, statuses), "network": False,
            "basis": "original typed runtime observations and a separately pinned scenario profile",
            "limits": ["Required roles are supplied by the reviewed profile.",
                       "A satisfied profile establishes only its declared observation scope."]}
