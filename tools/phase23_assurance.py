"""Independently grade the fixed credit-recovery implementation and specification."""
from contextlib import closing
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assessment
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
from phase2 import Queue


JOB = "48489423e4f945f8a62a35112504a7d8"
ARTIFACT_SHA256 = "1928bf85440a68555a8094ccfb8975c97a0b39828d93720270e2466d1d7836eb"
LABEL_SHA256 = "c6101743c97800e5d423f97ca56db40fd0207ce264ea9d58d79dcdc07ac71d3d"


def labels(root):
    data = bounded_read(local_path(root, "tests/labels/p23-credit-recovery.json"), 8192)
    if hashlib.sha256(data).hexdigest() != LABEL_SHA256:
        raise Blocked
    return json.loads(data)


def reference(values):
    collateral, draw = values["collateral"], values["draw"]
    original = values["funding_open"]
    reserve, deposit = values["initial_reserve"], values["recovery_deposit"]
    proceeds = values["liquidation_proceeds"]
    ltv = Fraction(values["ltv_numerator"], values["ltv_denominator"])
    if (not 0 < ltv <= 1 or not 0 < draw <= original or collateral <= 0 or proceeds != 0
            or min(reserve, deposit) < 0):
        raise Blocked
    primary, fallback = ((int(collateral * Fraction(values[f"{name}_price_tenths"], 10) * ltv))
                         for name in ("primary", "fallback"))
    if draw > min(primary, fallback):
        raise Blocked
    funding_close = original - draw
    reserve_used = min(reserve, draw - proceeds)
    loss = draw - proceeds - reserve_used
    if deposit > loss:
        raise Blocked
    cash_after_reserve = funding_close + reserve_used + proceeds
    cash_after_recovery = cash_after_reserve + deposit
    balance = loss - deposit
    combined = cash_after_recovery + draw + reserve - reserve_used
    if combined != original + reserve + deposit or reserve_used + deposit + balance != draw:
        raise Blocked
    return {"F23-" + name: amount for name, amount in {
        "PRIMARY-CAP": primary, "OPEN-FUNDING": original, "FUNDING-DECLINED": 1, "DECLINED-DEBT": 0,
        "DECLINED-CASH": original, "DECLINED-BORROWER": 0,
        "FALLBACK-CAP": fallback, "OVER-CAP-REJECTED": 1,
        "FUNDED-DEBT": draw, "FUNDED-CASH": funding_close, "FUNDED-BORROWER": draw,
        "CHARGED-OFF-DEBT": 0, "RESERVE-DEBIT": reserve - reserve_used,
        "RESERVE-CREDIT": cash_after_reserve, "OPEN-RESIDUAL": loss, "DUPLICATE-LOSS-REJECTED": 1,
        "EXCESS-CASH-REJECTED": 1, "NO-EXCESS-CASH": cash_after_reserve, "NO-EXCESS-RESIDUAL": loss,
        "RECOVERY-CREDIT": cash_after_recovery, "RECOVERY-BUDGET": 0, "FINAL-RESIDUAL": balance,
        "CLOSED-CASH-SUM": combined, "REPEAT-RECOVERY-REJECTED": 1,
    }.items()}


def evaluate(report, rubric):
    expected = reference(rubric["inputs"])
    if report["scope"]["manifest_sha256"] != rubric["fixture_manifest_sha256"]:
        raise Blocked
    labeled = rubric["expected"]
    specification_errors = sorted(key for key in expected.keys() | labeled.keys() if expected.get(key) != labeled.get(key))
    rows = report["property_results"]
    measured = {row["property"]: row for row in rows}
    if len(measured) != len(rows) or measured.keys() - expected.keys():
        raise Blocked
    verified = report["status"] == "completed" and report.get("artifact_verified") is True
    incorrect, incomplete, matched = [], [], []
    for key, value in expected.items():
        row = measured.get(key)
        if not verified or not row or row.get("evidence_kind") != "implementation_observation":
            incomplete.append(key)
            continue
        if row.get("expected") != value and key not in specification_errors:
            specification_errors.append(key)
        if type(row.get("observed")) is not int or row["observed"] != value:
            incorrect.append(key)
        else:
            matched.append(key)
    return {"job_status": report["status"], "matched": len(matched), "scored": len(expected),
            "incorrect": sorted(incorrect), "incomplete": sorted(incomplete), "unsupported": rubric["unsupported"],
            "specification_errors": sorted(specification_errors)}


def measured(queue, job=JOB):
    report = assessment.report(queue, job)
    if job == JOB and report.get("evidence_hash") != ARTIFACT_SHA256:
        raise Blocked
    return report


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--job", default=JOB)
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            result = evaluate(measured(queue, args.job), labels(ROOT))
        print(json.dumps(result, sort_keys=True))
        return 1 if any(result[key] for key in ("incorrect", "incomplete", "specification_errors")) else 0
    except (Blocked, KeyError, ValueError, OSError, TypeError):
        print('{"status":"blocked","code":"credit_evidence_or_reference_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
