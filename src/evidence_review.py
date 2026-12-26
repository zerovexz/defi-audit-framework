"""Review observed arithmetic outside the runner, using held-back reference equations."""
from math import isqrt

from engine_results import consolidate
from foundation import Blocked
import relations


MODEL_JOB = "4dc87cc02c834256a72eb0f1d36baec3"
MODEL_SHA256 = "2f16648794d85628ad79929299145a978cbe46fa1dc3a0021fe84873b7e68f21"
EPOCH_ASSUMPTIONS = "One funded epoch ending at tick 10, fixed sample principal 3:2, funding 11, floor rounding."
MATH_ASSUMPTIONS = "Nonnegative integers, nonzero mulDiv divisor, and a result representable in uint256."


def reward_states():
    funding = 11
    principal = (3, 2)
    total = sum(principal)
    a, b = [funding * p // total for p in principal]
    dust = funding - a - b
    # Sampler phases are early close, boundary, duplicate payout, final payout.
    return [[0, total, 0, 0, 0, 0], [1, total, a, b, 0, dust],
            [1, total, 0, b, a, dust], [1, total, 0, 0, a + b, dust]]


def location(source, symbol):
    declarations = [line for tool in source["tools"] if tool["tool"] == "pashov-package"
                    for line in tool["declarations"] if line["symbol"] == symbol]
    return declarations[0] if declarations else {"source": None, "line": None, "symbol": symbol}


def observation(source, prop, case, symbol, assumptions, kind, evidence):
    pointer = location(source, symbol)
    return {"property": prop, "case": case, "source": pointer["source"], "line": pointer["line"],
            "assumptions": assumptions, "kind": kind, "support": evidence}


def rewards(source, samples):
    if len(samples) != 13:
        raise Blocked
    states = reward_states()
    deltas = []
    rows = []
    selection = (("RWD-001", "closeEpoch", (0,)),
                 ("RWD-002", "closeEpoch", (2, 3, 4, 5)),
                 ("RWD-003", "bookPrincipal", (1,)))
    for index, (case, *actual) in enumerate(samples, 1):
        treatment = (("corrected", "early_close", "rounding")[(case - 1) // 4]
                     if case < 13 else "empty_epoch")
        expected = states[(case - 1) % 4] if case < 13 else [1, 0, 0, 0, 0, 11]
        if case != index or len(actual) != 6:
            raise Blocked
        mismatches = []
        for prop, symbol, columns in selection:
            # Compare payout quantities only at a legitimate finalized state.
            if prop == "RWD-002" and expected[0] != actual[0]:
                continue
            if any(actual[i] != expected[i] for i in columns):
                mismatches.append(prop)
                kind = ("reproduced_benchmark_failure" if treatment in {"early_close", "rounding"}
                        else "verified_deterministic_discrepancy")
                rows.append(observation(source, prop, treatment, symbol, EPOCH_ASSUMPTIONS, kind,
                                        {"engine": "fraction", "verdict": "observed_mismatch", "row": case,
                                         "expected": [expected[i] for i in columns],
                                         "observed": [actual[i] for i in columns]}))
        deltas.append({"row": case, "control": treatment, "expected": expected,
                       "observed": actual, "mismatches": mismatches})
    return deltas, rows


def integers(source, samples):
    if len(samples) != 6:
        raise Blocked
    checks = {1: ("average", lambda a, b, c: (a + b) // 2),
              2: ("mulDiv", lambda a, b, c: a * b // c),
              3: ("sqrt", lambda a, b, c: isqrt(a))}
    deltas = []
    rows = []
    for index, (row, operation, a, b, c, value) in enumerate(samples, 1):
        if operation not in checks or row != index or (operation == 2 and not c):
            raise Blocked
        symbol, derive = checks[operation]
        expected = derive(a, b, c)
        deltas.append({"row": row, "operation": symbol, "inputs": [a, b, c],
                       "expected": expected, "observed": value, "match": value == expected})
        if expected != value:
            rows.append(observation(source, f"MATH-{operation:03}", str(row), symbol, MATH_ASSUMPTIONS,
                                    "verified_deterministic_discrepancy",
                                    {"engine": "fraction", "verdict": "observed_mismatch", "row": row,
                                     "expected": expected, "observed": value}))
    return deltas, rows


def compare_abstract_stake(queue, deltas):
    try:
        prior = queue.report(MODEL_JOB)
    except Blocked:
        prior = {}
    if prior.get("artifact_verified") is not True or prior.get("evidence_hash") != MODEL_SHA256:
        return {"kind": "mathematical_model", "status": "unavailable", "code": "prior_model_evidence_missing"}
    return {"kind": "mathematical_model", "status": "qualified_comparison",
            "property": "RWD-003", "proof_scope": "Abstract stake-credit preservation of total principal.",
            "contract_check": "Observed total principal at recorded states after both bookings and during payouts.",
            "checked_rows": len(deltas), "mismatch_rows": [row["row"] for row in deltas if "RWD-003" in row["mismatches"]],
            "evidence": {"job": MODEL_JOB, "sha256": MODEL_SHA256},
            "limit": "Epoch timing, payout and dust are outside the Counterflow binding. No model-to-bytecode proof."}


def assess(queue, result, source, digest):
    scope = result["scope"]
    if (source.get("manifest_sha256") != scope["manifest_sha256"]
            or source.get("review_profile") != scope["review"]):
        raise Blocked
    profile = scope["review"]
    findings = []
    deltas = []
    comparison = None
    status = "skipped"
    if profile and result["status"] == "completed":
        recorder, = (row for row in source["tools"] if row["tool"] == "forge-package" and row["status"] == "completed")
        trace = recorder["observations"]
        if profile == "recorded_relations":
            deltas = relations.compare(trace, scope["specification"])
            for row in deltas:
                location_ref = (recorder.get("observation_locations", {}).get(str(row["row"]),
                                {"source": recorder["source"], "line": None})
                                if row["origin"] == "calibration_control" else location(source, row["symbol"]))
                row["location"] = location_ref
                if row["verdict"] == "mismatch":
                    kind = ("seeded_measurement_discrepancy" if row["origin"] == "calibration_control"
                            else "verified_deterministic_discrepancy")
                    item = observation(source, row["property"], str(row["row"]), row["symbol"],
                                                row["assumptions"], kind,
                                                {"engine": "fraction", "verdict": "observed_mismatch",
                                                 "row": row["row"], "expected": row["expected"],
                                                 "observed": row["observed"]})
                    item.update(source=location_ref["source"], line=location_ref["line"])
                    findings.append(item)
        else:
            deltas, findings = {"funded_epoch": rewards, "integer_math": integers}[profile](source, trace)
        for row in findings:
            row["support"].update(artifact_sha256=digest, origin="forge-package")
        if profile == "funded_epoch":
            comparison = compare_abstract_stake(queue, deltas)
        status = "completed"
    return {"status": status, "kind": "deterministic_post_run_review", "observations": deltas,
            "findings": consolidate(findings), "model_comparison": comparison,
            "conclusion_scope": "Only evaluated properties and recorded inputs support conclusions.",
            **({"specification_sha256": scope["specification_sha256"], "limitations": scope["specification"]["limitations"]}
               if profile == "recorded_relations" else {})}
