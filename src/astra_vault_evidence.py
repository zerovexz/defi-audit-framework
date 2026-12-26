"""Independently grade the fixed local withdrawal-priority implementation."""
from hashlib import sha256
import json
import re

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields


PROJECT = "astra-vault-unwind"
SOURCE = "assessments/" + PROJECT
REQUIREMENT = "vault-strategy-unwind"
PUBLISHED_JOB = "a2e59c6b11cf492b8814e5efbc07b288"
PUBLISHED_EVIDENCE_SHA256 = "83a51a02bc2b6c14f78e00e365550c7697f762860374e99396a75cccc9757b94"
CONTAINMENT = {"egress_denied", "host_paths_hidden", "immutable_input", "limits",
               "no_inherited_environment", "scratch_writable", "unprivileged_pid_namespace"}
MANIFEST_PIN = "6ef2cc8d09b79b76cbf26b78bfb94b02e0030f5654d6df463f8ea47c02fb6064"
LABELS_FILE = "tests/labels/astra-vault-unwind.json"
LABELS_PIN = "7a54f55c8013c03dbbf25d25489e239f02ead04b74ff3863b2107b4a1949bad4"
FIELDS = ("accepted", "liquid", "term", "first_wallet", "second_wallet",
          "first_shares", "second_shares", "supply")
LIMITATIONS = ("Fixed local test clock, plain ERC20 and matched one-to-one units. "
               "Ordinary withdrawals through liquid and term custody with no yield, fees or realized losses.")


def reference_traces(rubric):
    opening = rubric["opening"]
    shares = opening["shares"].copy()
    assets = [opening["liquid"], opening["term"]]
    wallets = [0, 0]
    opening_total = sum(assets)
    if opening_total != sum(shares):
        raise Blocked("opening_ledger_mismatch")

    resulting = {}
    for case in rubric["cases"]:
        owner, amount = case["owner"], case["amount"]
        allowed = assets[0]
        if not case["liquid_only"] and case["time"] >= rubric["unlock_at"]:
            allowed += assets[1]
        accepted = owner is None or 0 < amount <= min(shares[owner], allowed)

        liquid, term = case["liquid_paid"], case["term_paid"]
        if accepted != case["accepted"] or liquid + term != (amount if accepted else 0):
            raise Blocked("invalid_withdrawal_label")
        if liquid != (min(assets[0], amount) if accepted else 0) or term > assets[1]:
            raise Blocked("invalid_priority_label")

        assets[0] -= liquid
        assets[1] -= term
        if accepted and owner is not None:
            wallets[owner] += amount
            shares[owner] -= amount
        if sum(assets) != sum(shares) or sum(assets) + sum(wallets) != opening_total:
            raise Blocked("reference_conservation_mismatch")
        snapshot = (int(accepted), *assets, *wallets, *shares, sum(shares))
        resulting[case["id"]] = dict(zip(FIELDS, snapshot, strict=True))
    return resulting


def labels(root):
    raw = bounded_read(local_path(root, LABELS_FILE), 8192)
    if sha256(raw).hexdigest() != LABELS_PIN:
        raise Blocked("withdrawal_label_pin_mismatch")
    data = json.loads(raw, object_pairs_hook=unique_fields)
    if data["schema"] != 1:
        raise Blocked("unsupported_withdrawal_label_schema")
    return data


def measurements(report, evidence_sha256):
    if (type(evidence_sha256) is not str or re.fullmatch(r"[a-f0-9]{64}", evidence_sha256) is None
            or report["evidence_hash"] != evidence_sha256 or report["artifact_verified"] is not True
            or report["status"] != "completed"):
        raise Blocked("withdrawal_artifact_unverified")
    scope = report["scope"]
    if (scope["project"] != PROJECT or scope["source"] != SOURCE or scope["type"] != "admitted_package"
            or scope["environment"] != "isolated-local-wsl" or scope["network"] is not False
            or scope["manifest_sha256"] != MANIFEST_PIN or scope["compiler"] != "0.8.30"):
        raise Blocked("withdrawal_package_binding_mismatch")
    artifact = report["artifact"]
    calculated = sha256(json.dumps(artifact, sort_keys=True).encode("utf-8")).hexdigest()
    if artifact["id"] != report["id"] or calculated != evidence_sha256:
        raise Blocked("withdrawal_artifact_digest_mismatch")
    evidence = artifact["observation"]
    containment = evidence["containment"]
    if (evidence["manifest_sha256"] != MANIFEST_PIN or type(containment) is not dict
            or containment.keys() != CONTAINMENT or not all(value is True for value in containment.values())):
        raise Blocked("withdrawal_containment_unverified")
    forges = [tool for tool in evidence["tools"] if tool["tool"] == "forge-package" and tool["status"] == "completed"]
    if len(forges) != 1 or forges[0]["source"] != "checks/Observe.t.sol":
        raise Blocked("withdrawal_recorder_unverified")
    return forges[0]["observations"]


def compare(rows, expected):
    targets = [(case, field, value) for case, snapshot in expected.items() for field, value in snapshot.items()]
    if type(rows) is not list or len(rows) != len(targets):
        raise Blocked("withdrawal_measurement_count_changed")
    results = []
    for index, (row, (case, field, target)) in enumerate(zip(rows, targets, strict=True), 1):
        if (type(row) is not list or len(row) != 5 or row[0] != index
                or any(type(cell) is not int or not 0 <= cell < 2**256 for cell in row)):
            raise Blocked("withdrawal_measurement_invalid")
        measured = row[1]
        results.append({"case": case, "field": field, "row": index, "measured": measured,
                        "expected": target, "match": measured == target})
    return results


def grade(root, report, evidence_sha256):
    expected = reference_traces(labels(root))
    results = compare(measurements(report, evidence_sha256), expected)
    matched = sum(row["match"] for row in results)
    return {"job": report["id"], "sha256": evidence_sha256, "requirement": REQUIREMENT,
            "status": "verified" if matched == len(results) else "mismatch",
            "checks": [f"{row['case']}-{row['field']}" for row in results if row["match"]],
            "matched": matched, "total": len(results), "limitations": LIMITATIONS,
            "mismatches": [row for row in results if not row["match"]]}


def published(root, read_job):
    report = read_job(PUBLISHED_JOB)
    if report["id"] != PUBLISHED_JOB:
        raise Blocked("withdrawal_job_pin_mismatch")
    result = grade(root, report, PUBLISHED_EVIDENCE_SHA256)
    if result["status"] != "verified":
        raise Blocked("withdrawal_observations_disagree")
    return result
