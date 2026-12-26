"""Recheck curated requirement evidence against the queue and preserve evidence tiers."""
from collections import Counter
import hashlib
import json
import re

from foundation import Blocked, bounded_read, local_path
import spec_library
import coverage_reconciliation


SOURCE = "specifications/requirement-evidence-v1.json"
EXTENSION = "specifications/requirement-evidence-v2.json"
PHASE16 = "specifications/requirement-evidence-v3.json"
PHASE17 = "specifications/requirement-evidence-v4.json"
PHASE18 = "specifications/requirement-evidence-v5.json"
PHASE19 = "specifications/requirement-evidence-v6.json"
PHASE21 = "specifications/requirement-evidence-v7.json"
PHASE21_PIN = "6d8aae3addbc1757da500d17894d29d410d73ac70586a0c27653db807cc732bd"
PHASE22 = "specifications/requirement-evidence-v8.json"
PHASE22_PIN = "4014040461ddd80b4d96f8f31bad784ded1c7a6bb19817c96c5368a1f7be18df"
KINDS = {"implementation", "compiler", "model", "proof", "constraint"}


def matches(check):
    if "matched" in check:
        return check["matched"] is True
    for field in ("compatible", "valid"):
        if field in check:
            return (type(check[field]) is bool and type(check.get("expected")) is bool
                    and check[field] == check["expected"] and not check.get("disagreement"))
    return False


def anchored(report, anchor):
    if (report.get("artifact_verified") is not True or report.get("status") != "completed"
            or report.get("evidence_hash") != anchor["sha256"]):
        return False
    if "evidence_rule" in anchor:
        try:
            return coverage_reconciliation.check(report, anchor)
        except (KeyError, TypeError, ValueError):
            return False
    if anchor["tool"] == "implementation_observation":
        rows = [row for row in report.get("property_results", [])
                if row["property"] == anchor["property"] and row["requirement"] == anchor["requirement"]]
        return len(rows) == anchor["checks"] and all(row["status"] == "match" for row in rows)
    rows = [check for tool in report.get("engine_results", [])
            if tool["tool"] == anchor["tool"] and tool["status"] == "completed"
            for check in tool["measurements"].get("checks", []) if check["property"] == anchor["property"]]
    return len(rows) == anchor["checks"] and all(map(matches, rows))


def apply_liability_closure(root, qualification, read_job):
    path = local_path(root, PHASE22)
    if not path.is_file():
        return "absent"
    raw = bounded_read(path, 8192)
    if hashlib.sha256(raw).hexdigest() != PHASE22_PIN:
        raise Blocked
    closure = json.loads(raw)
    anchor = closure["anchor"]
    coverage_reconciliation.validate(anchor)
    entry = qualification[anchor["requirement"]]
    if entry["status"] != "partial" or entry["evidence"]["sha256"] != closure["supersedes"]:
        return "prior_evidence_unavailable"
    try:
        job = read_job(anchor["job"])
    except (Blocked, OSError):
        return "closure_evidence_unavailable"
    if not anchored(job, anchor):
        return "closure_evidence_unavailable"
    properties = set(anchor["properties"])
    bound = [row for row in job.get("property_results", []) if row["property"] in properties]
    if (len(bound) != len(properties) or {row["property"] for row in bound} != properties
            or any(row["requirement"] != anchor["requirement"] or row["status"] != "match"
                   or row["evidence_kind"] != "implementation_observation" for row in bound)):
        return "closure_evidence_unavailable"
    entry.update(status="verified", basis="verified_liability_closure",
                 prior_evidence=entry["evidence"], evidence=anchor)
    return "verified"


def report(root, read_job):
    catalog = spec_library.latest(root)
    qualification = {row["id"]: {"support": "documented", "catalog_support": row["support"],
                                 "status": "unverified", "basis": "awaiting_artifact_binding"}
                     for row in catalog["requirements"]}
    anchors = []
    for path in (SOURCE, EXTENSION, PHASE16, PHASE17, PHASE18, PHASE19, PHASE21):
        index = local_path(root, path)
        if index.is_file():
            raw = bounded_read(index, 32768 if path == PHASE21 else 16384)
            if path == PHASE21 and hashlib.sha256(raw).hexdigest() != PHASE21_PIN:
                raise Blocked
            anchors.extend(json.loads(raw)["anchors"])
    seen = set()
    checked = {}
    unresolved = []
    for row in anchors:
        requirement = row["requirement"]
        if (requirement not in qualification or requirement in seen or row["support"] not in KINDS
                or not re.fullmatch(r"[a-f0-9]{32}", row["job"])
                or not re.fullmatch(r"[a-f0-9]{64}", row["sha256"])
                or type(row["checks"]) is not int or not 1 <= row["checks"] <= 32):
            raise Blocked
        historical = "evidence_rule" in row
        if historical:
            coverage_reconciliation.validate(row)
        seen.add(requirement)
        if row["job"] not in checked:
            try:
                checked[row["job"]] = read_job(row["job"])
            except (Blocked, OSError):
                checked[row["job"]] = {}
        if anchored(checked[row["job"]], row):
            partial = bool(row.get("gap"))
            qualification[requirement].update(support=row["support"], status="partial" if partial else "verified",
                                              basis="reconciled_history" if historical else "verified_local_evidence",
                                              evidence=row)
        else:
            qualification[requirement]["basis"] = "anchor_did_not_reverify"
            unresolved.append(requirement)
    liability_closure = apply_liability_closure(root, qualification, read_job)
    counts = dict(Counter(row["support"] for row in qualification.values() if row["status"] == "verified"))
    partial = sorted(rid for rid, row in qualification.items() if row["status"] == "partial")
    return {"version": catalog["version"], "total": len(qualification),
            "with_executable_support": sum(counts.values()), "partially_supported": partial,
            "historical_reconciled": sum(row["basis"] == "reconciled_history" or "prior_evidence" in row
                                         for row in qualification.values()),
            "liability_closure": liability_closure,
            "support_counts": counts, "verified_anchors": len(anchors) - len(unresolved),
            "unresolved_anchors": unresolved, "requirements": qualification}
