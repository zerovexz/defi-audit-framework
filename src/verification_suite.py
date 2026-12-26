"""Check a separately committed grading key against immutable assertion evidence."""
from collections import Counter
import hashlib
import json

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields
import verification


LABEL_FILE = "tests/labels/p24-cross-package.json"
PHASE24_RUBRIC_SHA256 = "186ed2cdfb7b0d3ef2ed012754b83e87ce2546de3892d2b2fc30a71bbcf6b6d2"
EXECUTION_STATES = {"satisfied", "violated", "incomplete", "unsupported", "not_applicable"}


def read_labels(root, pin, file=LABEL_FILE):
    raw = bounded_read(local_path(root, file), 16384)
    if not verification.matches(verification.DIGEST, pin) or hashlib.sha256(raw).hexdigest() != pin:
        raise Blocked("grading_key_digest_mismatch")
    labels = json.loads(raw, object_pairs_hook=unique_fields)
    verification.fields(labels, ("schema", "plan", "plan_sha256", "bindings", "expected"))
    if (type(labels["schema"]) is not int or labels["schema"] != 1
            or type(labels["bindings"]) is not dict or type(labels["expected"]) is not dict
            or not all(isinstance(value, str) and value in EXECUTION_STATES for value in labels["expected"].values())):
        raise Blocked("invalid_grading_key")
    for binding in labels["bindings"].values():
        verification.fields(binding, ("job", "evidence_sha256"))
        if not verification.matches(verification.JOB, binding["job"]) or not verification.matches(
                verification.DIGEST, binding["evidence_sha256"]):
            raise Blocked("invalid_grading_key_binding")
    return labels


def score(result, expected):
    rows = result["checks"]
    if {row["id"] for row in rows} != expected.keys() or len(rows) != len(expected):
        raise Blocked("grading_obligation_set_changed")
    metrics = Counter(dict.fromkeys(("matched_judgments", "incorrect_judgments", "false_positives",
                                     "missed_expected_violations", "unsupported_checks", "incomplete_executions",
                                     "inapplicable_checks", "recorder_controls_detected"), 0))
    independent = {}
    verified_by_kind = {}
    if any(row["purpose"] == "specification_control" for row in rows):
        metrics["incorrect_specifications_detected"] = 0
    differences = []
    for row in rows:
        wanted = expected[row["id"]]
        actual = row["status"]
        if actual == wanted:
            metrics["matched_judgments"] += 1
            if row["purpose"] == "assessment" and actual == "satisfied":
                kind = row.get("evidence_kind", "implementation")
                verified_by_kind.setdefault(kind, {}).setdefault(row["requirement"], []).append(row["id"])
                if kind == "implementation":
                    independent.setdefault(row["requirement"], []).append(row["id"])
            if row["purpose"] == "recorder_control" and actual == "violated":
                metrics["recorder_controls_detected"] += 1
            if row["purpose"] == "specification_control" and actual == "violated":
                metrics["incorrect_specifications_detected"] += 1
        else:
            differences.append({"id": row["id"], "expected": wanted, "actual": actual})
            metrics["incorrect_judgments"] += 1
            metrics["false_positives"] += int(wanted == "satisfied" and actual == "violated")
            metrics["missed_expected_violations"] += int(wanted == "violated" and actual == "satisfied")
        if actual in ("unsupported", "incomplete", "not_applicable"):
            metric = {"unsupported": "unsupported_checks", "incomplete": "incomplete_executions",
                      "not_applicable": "inapplicable_checks"}[actual]
            metrics[metric] += 1
    return {"metrics": dict(metrics), "differences": differences, "verified_assessment_checks": independent,
            "verified_by_kind": verified_by_kind, "benchmark_size": len(rows), "implementation_defect_recall": None}


def grade(root, read_job, pin, file=LABEL_FILE):
    labels = read_labels(root, pin, file)
    plan = verification.read_plan(root, labels["plan"], labels["plan_sha256"])
    bindings = {alias: row["job"] for alias, row in labels["bindings"].items()}
    digests = {row["job"]: row["evidence_sha256"] for row in labels["bindings"].values()}

    def pinned(job):
        value = read_job(job)
        if value.get("evidence_hash") != digests[job]:
            raise Blocked("grading_evidence_digest_mismatch")
        return value

    result = verification.evaluate(plan, bindings, pinned)
    return dict(score(result, labels["expected"]), analysis=result,
                plan_sha256=labels["plan_sha256"], rubric_sha256=pin)
