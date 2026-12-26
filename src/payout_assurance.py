"""Independently grade the fixed FIFO payout test-assurance measurement."""
import hashlib
import json

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields


TOOL = "payout-mutation"
PROFILE = "payout-test-assurance"
ROOT_FIXTURE = "fixtures/test-assurance/payout_reference.py"
FIXTURE_PIN = "7f447668f11b2b0a8cfcc0d279479b64e0aac48c704f906063c9c6ed9f9626fd"
LABEL_PATH = "tests/labels/astra-payout-assurance.json"
LABEL_PIN = "1fc2ac57c6325c2f7a9e185c1eb87c47ee37ccbe3a0059ab1efa9f31ab47ce1e"
CONTAINMENT = {"egress_denied", "host_paths_hidden", "immutable_input", "limits",
               "no_inherited_environment", "scratch_writable", "unprivileged_pid_namespace"}


def exact(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def labels(root):
    raw = bounded_read(local_path(root, LABEL_PATH), 8192)
    if hashlib.sha256(raw).hexdigest() != LABEL_PIN:
        raise Blocked("payout_mutation_labels_changed")
    document = json.loads(raw, object_pairs_hook=unique_fields)
    if document["schema"] != 1 or document["source_sha256"] != FIXTURE_PIN:
        raise Blocked("unexpected_payout_assurance_labels")
    return document


def compare(observation, expected):
    domain = {key: expected[key] for key in ("min_budget", "max_budget", "min_claim", "max_claim", "claim_count")}
    if (observation.get("source_sha256") != expected["source_sha256"]
            or not exact(observation.get("domain"), domain)
            or not exact(observation.get("input_count"), expected["input_count"])):
        raise Blocked("payout_mutation_domain_mismatch")
    observations = observation["checks"]
    rows = {row["case"]: row for row in observations}
    if len(rows) != len(observations) or rows.keys() != expected["controls"].keys():
        raise Blocked("payout_mutation_cases_mismatch")
    source_digests = [row["source_sha256"] for row in observations]
    if (any(type(digest) is not str or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest) for digest in source_digests)
            or len(set(source_digests)) != len(rows)
            or rows["original"]["source_sha256"] != expected["source_sha256"]):
        raise Blocked("payout_mutation_source_mismatch")
    checks = {}
    counts = {"aggregate_detected": 0, "augmented_detected": 0, "observable_mutants": 0, "equivalent_in_domain": 0}
    for case, row in rows.items():
        failures = row["aggregate_failures"]
        priority_passed = row["priority_passed"]
        mismatches = row["exact_mismatches"]
        if (type(priority_passed) is not bool
                or any(type(count) is not int or not 0 <= count <= expected["input_count"]
                       for count in (failures, mismatches))):
            raise Blocked("payout_mutation_observation_shape")
        observed = {"aggregate_passed": failures == 0, "priority_passed": priority_passed,
                    "exact_mismatches": mismatches, "first_divergence": row["first_divergence"]}
        checks[case] = exact(observed, expected["controls"][case])
        if case == "original":
            continue
        if mismatches:
            counts["observable_mutants"] += 1
            counts["aggregate_detected"] += int(bool(failures))
            counts["augmented_detected"] += int(bool(failures) or not priority_passed)
        else:
            counts["equivalent_in_domain"] += 1
    return {"status": "verified" if all(checks.values()) else "mismatch", "checks": checks,
            "input_count": expected["input_count"], **counts}


def review(root, report):
    scope = report["scope"]
    if (report.get("status") != "completed" or report.get("artifact_verified") is not True
            or scope.get("type") != "model_suite" or scope.get("network") is not False
            or scope.get("engines") != [TOOL]
            or scope.get("verification_input_sha256") != {ROOT_FIXTURE: FIXTURE_PIN}):
        raise Blocked("payout_mutation_scope_unverified")
    observation = report["artifact"]["observation"]
    controls = observation.get("containment")
    if (type(controls) is not dict or controls.keys() != CONTAINMENT
            or not all(value is True for value in controls.values())):
        raise Blocked("payout_mutation_containment_unverified")
    measurements = [row for row in observation["tools"] if row["tool"] == TOOL and row["status"] == "completed"]
    if len(measurements) != 1:
        raise Blocked("payout_mutation_measurement_unavailable")
    result = compare(measurements[0], labels(root))
    return dict(result, job=report["id"], evidence_sha256=report["evidence_hash"])
