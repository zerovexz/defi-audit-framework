"""Apply a reviewed, typed assertion plan to immutable local runtime observations."""
from collections import Counter
import hashlib
import json
import operator
import re

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields
import defensive_catalog
import spec_library
import verification_sources


NAME = re.compile(r"[a-z][a-z0-9-]{0,47}")
PROPERTY = re.compile(r"[A-Z0-9][A-Z0-9-]{1,39}")
DIGEST = re.compile(r"[a-f0-9]{64}")
JOB = re.compile(r"[a-f0-9]{32}")
PLAN = re.compile(r"specifications/assurance/[a-z][a-z0-9-]{0,47}\.json")
ADJUDICATION = re.compile(r"research/adjudications/[a-z][a-z0-9-]{0,47}\.json")
OPERATORS = {"equal": operator.eq, "at_most": operator.le}
ARITHMETIC = {"sum": operator.add, "difference": operator.sub, "min": min, "max": max}
ORIGINS = {"independent_reference", "benchmark_specification", "calibration_control"}
RESERVED = {"actual", "expected"}
PLAN_BYTES = 128 * 1024


def fields(obj, keys):
    if type(obj) is not dict or set(obj) != set(keys):
        raise Blocked("invalid_assertion_shape")


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def number(value, bound):
    return type(value) is int and 0 <= value < bound


def description(value):
    return isinstance(value, str) and 1 <= len(value) <= 480 and value.isprintable()


def term(node, facts, depth=0):
    if depth > 7 or type(node) is not dict:
        raise Blocked("assertion_expression_too_deep")
    if set(node) == {"fact"}:
        fact = node["fact"]
        if not matches(NAME, fact) or fact not in facts:
            raise Blocked("undefined_observation")
        return facts[fact]["unit"], {fact}
    if set(node) == {"value", "unit"}:
        if not matches(NAME, node["unit"]) or not number(node["value"], 2**256):
            raise Blocked("invalid_typed_literal")
        return node["unit"], set()
    if set(node) == {"op", "left", "right"} and node["op"] in ARITHMETIC:
        left, used_left = term(node["left"], facts, depth + 1)
        right, used_right = term(node["right"], facts, depth + 1)
        if left != right:
            raise Blocked("mixed_units")
        return left, used_left | used_right
    if set(node) == {"op", "operand", "numerator", "denominator"} and node["op"] in ("floor", "ceil"):
        if (not number(node["numerator"], 2**64) or node["numerator"] == 0
                or not number(node["denominator"], 2**64) or node["denominator"] == 0):
            raise Blocked("invalid_ratio")
        return term(node["operand"], facts, depth + 1)
    if set(node) == {'op', 'operand', 'from_unit', 'unit', 'numerator', 'denominator', 'rounding', 'basis'} and node['op'] == 'convert':
        source, used = term(node['operand'], facts, depth + 1)
        if (not matches(NAME, node['from_unit']) or source != node['from_unit']
                or not matches(NAME, node['unit']) or node['unit'] == source
                or not number(node['numerator'], 2**64) or node['numerator'] == 0
                or not number(node['denominator'], 2**64) or node['denominator'] == 0
                or node['rounding'] not in ('floor', 'ceil') or not description(node['basis'])):
            raise Blocked('invalid_reviewed_unit_conversion')
        return node['unit'], used
    raise Blocked("unknown_assertion_expression")


def comparison(predicate, facts):
    fields(predicate, ("relation", "left", "right"))
    if predicate["relation"] not in OPERATORS or predicate["left"] == predicate["right"]:
        raise Blocked("invalid_comparison")
    left, used_left = term(predicate["left"], facts)
    right, used_right = term(predicate["right"], facts)
    if left != right:
        raise Blocked("mixed_units")
    if not used_left | used_right:
        raise Blocked("observation_required")
    return left, used_left | used_right


def validate(plan, requirements):
    fields(plan, ("schema", "description", "packages", "checks"))
    if (type(plan["schema"]) is not int or plan["schema"] not in (1, 2) or not description(plan["description"])
            or type(plan["packages"]) is not dict or not 1 <= len(plan["packages"]) <= 12
            or type(plan["checks"]) is not list or not 1 <= len(plan["checks"]) <= 96):
        raise Blocked("invalid_assertion_plan")
    multi = plan["schema"] == 2
    for name, pack in plan["packages"].items():
        fields(pack, ("project", "manifest_sha256", "measurements", "route", "input_sha256")
               if multi else ("project", "manifest_sha256", "measurements"))
        route = pack.get("route", "solidity")
        if route not in verification_sources.ROUTES or multi and not matches(DIGEST, pack["input_sha256"]):
            raise Blocked("invalid_evidence_route")
        if (not matches(NAME, name) or not matches(NAME, pack["project"])
                or not matches(DIGEST, pack["manifest_sha256"])
                or type(pack["measurements"]) is not dict or not 1 <= len(pack["measurements"]) <= 64):
            raise Blocked("invalid_package_binding")
        properties = set()
        for label, fact in pack["measurements"].items():
            if route == "solidity":
                fields(fact, ("property", "unit", "origin"))
                key = fact["property"]
            else:
                fields(fact, ("property", "unit", "origin", "case", "metric"))
                if not verification_sources.check_measurement(route, fact):
                    raise Blocked("invalid_route_measurement")
                key = (fact["property"], fact["case"], fact["metric"])
            if (not matches(NAME, label) or label in RESERVED or not matches(PROPERTY, fact["property"])
                    or not matches(NAME, fact["unit"]) or fact["origin"] not in ORIGINS or key in properties):
                raise Blocked("invalid_measurement_binding")
            properties.add(key)
    seen = set()
    for check in plan["checks"]:
        fields(check, ("id", "package", "requirement", "purpose", "assumptions", "limit", "when", "assert"))
        if (not matches(NAME, check["id"]) or check["id"] in seen or check["package"] not in plan["packages"]
                or check["requirement"] not in requirements
                or check["purpose"] not in (("assessment", "recorder_control", "specification_control")
                                             if multi else ("assessment", "recorder_control"))
                or not description(check["assumptions"]) or not description(check["limit"])):
            raise Blocked("invalid_reviewed_obligation")
        seen.add(check["id"])
        facts = plan["packages"][check["package"]]["measurements"]
        _, used = comparison(check["assert"], facts)
        if check["when"] is not None:
            _, required = comparison(check["when"], facts)
            used |= required
        has_control = any(facts[label]["origin"] == "calibration_control" for label in used)
        if has_control != (check["purpose"] == "recorder_control"):
            raise Blocked("recorded_controls_require_explicit_scope")
        if check["purpose"] == "specification_control" and plan["packages"][check["package"]]["route"] != "formal":
            raise Blocked("specification_control_requires_formal_evidence")
    return plan


def read_plan(root, path, sha256):
    if not matches(PLAN, path) or not matches(DIGEST, sha256):
        raise Blocked("invalid_review_plan_pin")
    try:
        data = bounded_read(local_path(root, path), PLAN_BYTES)
    except Blocked:
        raise Blocked('assertion_plan_file_limit_or_type') from None
    if hashlib.sha256(data).hexdigest() != sha256:
        raise Blocked("review_plan_digest_mismatch")
    requirement_ids = {row["id"] for row in spec_library.latest(root)["requirements"]}
    plan = json.loads(data, object_pairs_hook=unique_fields)
    if isinstance(plan, dict) and plan.get("schema") == 2:
        requirement_ids.update(row["id"] for row in defensive_catalog.gaps(root)["gaps"])
    return validate(plan, requirement_ids)


def values(report, pack):
    route = pack.get("route", "solidity")
    if route != "solidity":
        return verification_sources.model_values(report, pack)
    scope = report.get("scope", {})
    if (scope.get("type") != "admitted_package" or scope.get("network") is not False
            or scope.get("project") != pack["project"] or scope.get("manifest_sha256") != pack["manifest_sha256"]):
        return "unsupported", {}, "package_binding_mismatch"
    if report.get("status") != "completed" or report.get("artifact_verified") is not True:
        return "incomplete", {}, "verified_completed_artifact_required"
    artifact = report.get("artifact", {})
    if "input_sha256" in pack and artifact.get("input_sha256") != pack["input_sha256"]:
        return "unsupported", {}, "input_pin_mismatch"
    evidence = artifact.get("observation")
    if not isinstance(evidence, dict) or evidence.get("manifest_sha256") != pack["manifest_sha256"]:
        return "incomplete", {}, "artifact_manifest_mismatch"
    forge = [item for item in evidence.get("tools", []) if item["tool"] == "forge-package" and item["status"] == "completed"]
    if len(forge) != 1:
        return "incomplete", {}, "verified_recorder_required"
    spec = scope.get("specification", {}).get("checks", [])
    origins = {row["property"]: (index, row["origin"]) for index, row in enumerate(spec, 1)}
    trace = forge[0].get("observations")
    if type(trace) is not list or len(trace) > len(spec) or len(origins) != len(spec):
        return "incomplete", {}, "invalid_recorded_trace"
    output = {}
    for label, reference in pack["measurements"].items():
        binding = origins.get(reference["property"])
        if not binding or binding[1] != reference["origin"]:
            continue
        row = trace[binding[0] - 1] if binding[0] <= len(trace) else None
        if (type(row) is list and len(row) == 5 and row[0] == binding[0]
                and all(number(value, 2**256) for value in row)):
            output[label] = {"value": row[1], "row": binding[0], **reference}
    return "available", output, None


def evaluate_term(node, readings):
    if "fact" in node:
        return readings[node["fact"]]["value"]
    if "value" in node:
        return node["value"]
    operation = node["op"]
    if operation in ARITHMETIC:
        return ARITHMETIC[operation](evaluate_term(node["left"], readings), evaluate_term(node["right"], readings))
    value = evaluate_term(node["operand"], readings) * node["numerator"]
    divisor = node["denominator"]
    rounding = node['rounding'] if operation == 'convert' else operation
    return value // divisor if rounding == "floor" else -(-value // divisor)


def compare(predicate, readings):
    left = evaluate_term(predicate["left"], readings)
    right = evaluate_term(predicate["right"], readings)
    return OPERATORS[predicate["relation"]](left, right), left, right


def assessment_digest(result):
    evidence = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(evidence).hexdigest()


def adjudicate(root, path, sha256, result):
    if not matches(ADJUDICATION, path) or not matches(DIGEST, sha256):
        raise Blocked("invalid_adjudication_pin")
    data = bounded_read(local_path(root, path), 32768)
    if hashlib.sha256(data).hexdigest() != sha256:
        raise Blocked("adjudication_digest_mismatch")
    review = json.loads(data, object_pairs_hook=unique_fields)
    fields(review, ("schema", "plan_sha256", "assessment_sha256", "decisions"))
    if (type(review["schema"]) is not int or review["schema"] != 1
            or review["plan_sha256"] != result["plan_sha256"]
            or review["assessment_sha256"] != assessment_digest(result)
            or type(review["decisions"]) is not dict):
        raise Blocked("adjudication_evidence_binding_mismatch")
    status = {row["id"]: row["status"] for row in result["checks"] if row["purpose"] == "assessment"}
    if review["decisions"].keys() - status.keys():
        raise Blocked("unknown_adjudication_obligation")
    for identifier, item in review["decisions"].items():
        fields(item, ("disposition", "reason"))
        if (item["disposition"] not in ("acknowledged", "needs_review", "deferred")
                or not description(item["reason"])
                or (item["disposition"] == "acknowledged" and status[identifier] not in ("satisfied", "violated"))):
            raise Blocked("inadmissible_adjudication")
    return {"status": "recorded", "sha256": sha256, "decisions": review["decisions"],
            "unadjudicated_assessment_checks": sorted(status.keys() - review["decisions"].keys())}


def evaluate(plan, bindings, read_job):
    if bindings.keys() - plan["packages"].keys() or any(not matches(JOB, job) for job in bindings.values()):
        raise Blocked("invalid_evidence_job_binding")
    packages, by_package = {}, {}
    for alias, pack in plan["packages"].items():
        job = bindings.get(alias)
        if job is None:
            state, readings, reason, digest = "unsupported", {}, "no_approved_job_binding", None
        else:
            try:
                report = read_job(job)
                state, readings, reason = values(report, pack)
                digest = report.get("evidence_hash")
            except (Blocked, OSError, TypeError, KeyError):
                state, readings, reason, digest = "incomplete", {}, "artifact_read_failed", None
        packages[alias] = {"project": pack["project"], "job": job, "evidence_sha256": digest,
                           "status": state, "reason": reason}
        if plan["schema"] == 2:
            packages[alias]["route"] = pack["route"]
            packages[alias]["evidence_kind"] = verification_sources.ROUTES[pack["route"]][1]
        by_package[alias] = readings
    rows = []
    for obligation in plan["checks"]:
        alias = obligation["package"]
        readings = by_package[alias]
        source = packages[alias]
        row = {key: obligation[key] for key in ("id", "package", "requirement", "purpose", "assumptions", "limit")}
        if plan["schema"] == 2:
            row["evidence_kind"] = source["evidence_kind"]
        if source["status"] != "available":
            row.update(status=source["status"], reason=source["reason"])
        else:
            facts = plan["packages"][alias]["measurements"]
            unit, selected = comparison(obligation["assert"], facts)
            guard = obligation["when"]
            _, guarded = comparison(guard, facts) if guard is not None else (None, set())
            used = selected | guarded
            row["observations"] = {name: readings[name] for name in sorted(used & readings.keys())}
            if guarded - readings.keys():
                row.update(status="incomplete", reason="required_guard_measurement_unavailable")
            elif guard is not None and not compare(guard, readings)[0]:
                row.update(status="not_applicable", reason="reviewed_precondition_false")
            elif selected - readings.keys():
                row.update(status="incomplete", reason="required_measurement_unavailable")
            else:
                passed, left, right = compare(obligation["assert"], readings)
                row.update(status="satisfied" if passed else "violated", unit=unit,
                           comparison=obligation["assert"]["relation"], left=left, right=right)
        rows.append(row)
    totals = Counter(row["status"] for row in rows)
    return {"schema": 1, "review": plan["description"], "packages": packages, "checks": rows,
            "status_counts": dict(sorted(totals.items())), "ai": "separate_advisory", "network": False}
