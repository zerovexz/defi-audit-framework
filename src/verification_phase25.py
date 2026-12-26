"""Check the Phase 25 coverage gates against raw observations and separate reference arithmetic."""
from fractions import Fraction
import hashlib
import json

import defensive_catalog
from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields
import verification_suite


LABEL_FILE = "tests/labels/p25-multisource.json"
LABEL_PIN = "ae700f7aa3745ea7d9ba9cccd4aec2d158c3a3e7f0789a78b8328c0345e9c2ff"
GATE_FILE = "specifications/assurance/phase25-closures.json"
GATE_PIN = "c41d8df5b1583b56e914e6f9cee385ec9b0c9a632196b8d2f5b4c826199483a7"


def cash_partition(debt, proceeds, available_reserve):
    loss = max(0, debt - proceeds - available_reserve)
    from_buyer = debt - max(0, debt - proceeds)
    from_reserve = debt - from_buyer - loss
    surplus = max(0, proceeds - debt)
    if from_buyer + from_reserve + loss != debt or from_buyer + surplus != proceeds:
        raise Blocked("closeout_reference_inconsistent")
    return from_buyer + from_reserve, available_reserve - from_reserve, surplus, loss


def quote_price(samples, now):
    return next((lower for lower, upper, stamp in samples
                 if lower > 0 and 0 <= now - stamp <= 2 and 0 <= upper - lower <= 1), None)


def can_apply(now, scheduled, still_delegated, same_epoch, unused=True):
    age = now - scheduled
    return int(still_delegated and same_epoch and unused and age in (3, 4, 5))


def reference_cases():
    surplus = cash_partition(100, 120, 25)
    shortfall = cash_partition(100, 60, 25)
    troubled = ((2, 5, 21), (3, 3, 20))
    if quote_price(troubled, 24) is not None:
        raise Blocked("oracle_reference_inconsistent")
    return {
        "collateral-transition-health": ("credit", {
            "solvency-withdraw-reject": int(100 <= 83 * 2 * Fraction(3, 5)),
            "solvency-rejected-collateral": 100,
            "solvency-withdraw-collateral": 100 - 10,
            "solvency-realloc-reject": int(100 <= (90 - 7) * 2 * Fraction(3, 5)),
            "solvency-realloc-posted": 90 - 6,
            "solvency-realloc-reserve": 6,
            "solvency-at-limit": int(84 * 2 * Fraction(3, 5)),
        }),
        "oracle-recovery-confidence": ("credit", {
            "oracle-fallback-valuation": 84 * quote_price(troubled, 21),
            "oracle-stale-request": 0,
            "oracle-stale-posted": 84,
            "oracle-stale-debt": 100,
            "oracle-recovered-valuation": 83 * quote_price(((3, 3, 24), troubled[1]), 24),
        }),
        "priced-closeout-surplus": ("credit", {
            "surplus-lender": 100 + surplus[0],
            "surplus-reserve": surplus[1],
            "surplus-borrower-surplus": surplus[2],
            "surplus-residual": surplus[3],
            "shortfall-lender": 100 + shortfall[0],
            "shortfall-reserve": shortfall[1],
            "shortfall-borrower-surplus": shortfall[2],
            "shortfall-residual": shortfall[3],
            "surplus-conservation": 200 + 25 + 150,
            "shortfall-conservation": 200 + 25 + 150,
        }),
        "composed-role-revocation": ("role", {
            "early-rate": can_apply(102, 100, True, True),
            "early-reserve": can_apply(102, 100, True, True),
            "revoked-rate": can_apply(103, 100, False, False),
            "revoked-reserve": can_apply(103, 100, False, False),
            "old-rate-invalid": can_apply(104, 100, True, False),
            "old-reserve-invalid": can_apply(104, 100, True, False),
            "new-rate-accept": can_apply(108, 105, True, True),
            "new-reserve-accept": can_apply(110, 105, True, True),
            "repeat-rate-reject": can_apply(108, 105, True, True, unused=False),
            "expired-reserve-reject": can_apply(117, 111, True, True),
        }),
        "vyper-component-settlement": ("vyper", {
            "obs-5": 120 - 70,
            "obs-6": 70,
            "obs-8": int(65 <= 120 - 70),
            "obs-11": 65,
            "obs-12": 120 - 70 + 30,
            "obs-14": 120 - 70 + 30 - 65,
            "obs-15": 65,
            "obs-19": 120 + 30,
        }),
    }


def reference_review(rows):
    observed = {}
    for row in rows:
        for key, reading in row.get("observations", {}).items():
            pair = (row["package"], key)
            if pair in observed and observed[pair] != reading["value"]:
                raise Blocked("conflicting_measurements")
            observed[pair] = reading["value"]
    result = {}
    for requirement, (package, expected) in reference_cases().items():
        matches, deviations, missing = 0, [], []
        for key, value in expected.items():
            pair = (package, key)
            if pair not in observed:
                missing.append(key)
            elif observed[pair] != value:
                deviations.append(key)
            else:
                matches += 1
        result[requirement] = {"expected": len(expected), "matched": matches, "deviations": deviations, "missing": missing}
    return result


def confirmed_gates(root, analysis, grade, reference):
    raw = bounded_read(local_path(root, GATE_FILE), 16384)
    if hashlib.sha256(raw).hexdigest() != GATE_PIN:
        raise Blocked("coverage_gate_digest_mismatch")
    gate = json.loads(raw, object_pairs_hook=unique_fields)
    allowed = {item["id"] for item in defensive_catalog.gaps(root)["gaps"]}
    if gate["schema"] != 1 or gate["closures"].keys() - allowed:
        raise Blocked("invalid_coverage_gate")
    by_id = {row["id"]: row for row in analysis["checks"]}
    passed = {}
    for requirement, item in gate["closures"].items():
        identifiers = item["checks"]
        if not identifiers or len(set(identifiers)) != len(identifiers):
            raise Blocked("invalid_coverage_gate_checks")
        if (reference[requirement]["matched"] != reference[requirement]["expected"]
                or not set(identifiers) <= set(grade["verified_assessment_checks"].get(requirement, ()))):
            continue
        rows = [by_id[identifier] for identifier in identifiers]
        aliases = {row["package"] for row in rows}
        if len(aliases) != 1 or any(row["evidence_kind"] != "implementation" for row in rows):
            raise Blocked("coverage_gate_requires_observed_implementation")
        alias, = aliases
        source = analysis["packages"][alias]
        passed[requirement] = {"job": source["job"], "sha256": source["evidence_sha256"],
                               "checks": identifiers, "limitations": item["limitations"]}
    return passed


def review(root, read_job):
    grade = verification_suite.grade(root, read_job, LABEL_PIN, LABEL_FILE)
    analysis = grade["analysis"]
    reference = reference_review(analysis["checks"])
    return dict(grade, reference=reference, closures=confirmed_gates(root, analysis, grade, reference))
