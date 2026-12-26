"""Grade the archived Phase 26 engine controls from exact, qualified evidence."""
import hashlib
import json

from foundation import Blocked, bounded_read, local_path
from model_scope import VERIFICATION_INPUTS
from package_gate import unique_fields


LABEL_FILE = "tests/labels/p26-engine-controls.json"
LABEL_PIN = "4bd470d0bce7b880b21f567150789acab1b79d899c0bf73b3c3148e491f04fb3"
BINDINGS = {
    "ortools": ("p26-ortools", "71bda79c62bb48b5b0fb939808b67996",
                "7155b459e1ba6f0d4c0c94c0453d7a1559142c1edfa7cf74257a4ef21578c026"),
    "clippy": ("p26-clippy", "a81cbf020cc34c999fd479e22a91a4cb",
               "be268dae0324e89671138ab56765b937efc06d03df55def4ac3ba42d5f8cfb06"),
    "why3": ("p26-why3", "3e40b9d42f7548a7800d9e5c8c0d367d",
             "47acb700ad9044ceb666df0f022756969c463206319a758e3b19bed58bb288ec"),
    "quint": ("p26-quint-v2", "439d9f1d48ea45b995efb7a081fc128e",
              "53bed5738a147d7db7f552ff1a8dede1103796a269438f3b11252c77fbc44163"),
    "geth-evm": ("p26-evm-state-v2", "71a0ffb03a7b407a960b7962e8ff8703",
                 "9a6023c46986e62f1b72b9286c674276465dfc40b0254844c21eca83d08b538f"),
}
CONFORMANCE = "bytecode-state-conformance"
CONFORMANCE_LIMIT = ("Pinned London bytecode and matching opening storage in Go Ethereum and Forge. "
                     "Two fresh calls covering commit and rollback, returned bytes and two storage slots.")


def exact(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def labels(root):
    raw = bounded_read(local_path(root, LABEL_FILE), 8192)
    if hashlib.sha256(raw).hexdigest() != LABEL_PIN:
        raise Blocked("engine_grading_key_changed")
    document = json.loads(raw, object_pairs_hook=unique_fields)
    if document["schema"] != 1 or document.keys() - {"schema"} != BINDINGS.keys():
        raise Blocked("invalid_engine_grading_key")
    return document


def observation(engine, read_job):
    project, job, digest = BINDINGS[engine]
    report = read_job(job)
    scope = report["scope"]
    if (report["id"] != job or report["evidence_hash"] != digest or report["artifact_verified"] is not True
            or report["status"] != "completed" or scope["type"] != "model_suite" or scope["project"] != project
            or scope["network"] is not False or scope["engines"] != [engine]
            or scope["verification_input_sha256"] != VERIFICATION_INPUTS[engine]):
        raise Blocked("engine_scope_or_evidence_mismatch")
    evidence = report["artifact"]["observation"]
    if not evidence["containment"] or not all(value is True for value in evidence["containment"].values()):
        raise Blocked("engine_containment_unverified")
    (tool,) = (row for row in evidence["tools"] if row["tool"] == engine and row["status"] == "completed")
    if engine == "geth-evm" and not any(row["tool"] == "forge-state" and row["status"] == "completed"
                                       for row in evidence["tools"]):
        raise Blocked("independent_runtime_missing")
    return tool


def cases(tool, expected):
    rows = {row["case"]: row for row in tool["checks"]}
    if len(rows) != len(tool["checks"]) or rows.keys() != set(expected):
        raise Blocked("engine_control_set_changed")
    return rows


def compare(engine, observed, expected):
    if engine == "clippy":
        (record,) = observed["checks"]
        return {"exact_diagnostic": exact(observed["findings"], expected["findings"]),
                "clean_control": not any(item["line"] in expected["clean_lines"] for item in observed["findings"]),
                "locked_workspace": exact(record["packages"], expected["packages"])}
    if engine == "quint":
        rows = cases(observed, ("partition", "opposed"))
        good, bad = rows["partition"], rows["opposed"]
        terminal = bad["terminal"]
        return {"sampled_partition": (good["verdict"] == "sampled_invariants_hold"
                                        and all(exact(good[key], expected[key]) for key in ("seed", "samples", "steps"))),
                "opposed_trace": (bad["verdict"] == "sampled_invariant_rejected" and exact(bad["seed"], expected["seed"])
                                  and terminal["available"] == {"#bigint": str(expected["available"])}
                                  and terminal["pending"] == {"#set": []}
                                  and sorted(int(item["#bigint"]) for item in terminal["settled"]["#set"])
                                      == expected["settled"])}
    rows = cases(observed, expected)
    if engine == "ortools":
        return {key: exact(row["observed"], expected[key]) for key, row in rows.items()}
    if engine == "why3":
        return {f"{key}-{index + 1}": verdict == wanted
                for key, wanted in (("correct", "unsat"), ("opposed", "sat"))
                for index, verdict in enumerate(proof_vector(rows[key], expected[key]))}
    if engine == "geth-evm":
        return {f"{runtime}-{case}": exact(row[runtime], expected[case])
                for case, row in rows.items() for runtime in ("geth", "forge")}
    raise Blocked("unrecognized_review_engine")


def proof_vector(row, count):
    obligations = row["obligations"]
    if len(obligations) != count or len({goal["query"] for goal in obligations}) != count:
        raise Blocked("generated_obligation_count_changed")
    return [goal["verdict"] for goal in obligations]


def review(root, read_job):
    rubric = labels(root)
    results = {}
    for engine, (project, job, digest) in BINDINGS.items():
        try:
            tool = observation(engine, read_job)
            checks = compare(engine, tool, rubric[engine])
            results[engine] = {"project": project, "job": job, "evidence_sha256": digest,
                               "status": "verified" if all(checks.values()) else "mismatch",
                               "checks": checks, "version": tool["version"]}
        except (Blocked, KeyError, TypeError, ValueError, OSError):
            results[engine] = {"project": project, "job": job, "status": "blocked", "checks": {}}
    return results


def conformance(root, read_job):
    tool = observation("geth-evm", read_job)
    checks = compare("geth-evm", tool, labels(root)["geth-evm"])
    if not all(checks.values()):
        raise Blocked("independent_evm_measurement_mismatch")
    _, job, digest = BINDINGS["geth-evm"]
    return {"job": job, "sha256": digest, "checks": list(checks), "limitations": CONFORMANCE_LIMIT}
