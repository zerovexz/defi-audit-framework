"""Independently grade Phase 24 assertions and verify the vault rounding intervals."""
from contextlib import closing
from fractions import Fraction
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assessment
from foundation import Blocked, DiagnosticParser, ROOT, local_path
from phase2 import Queue
import verification_suite


RUBRIC_SHA256 = verification_suite.PHASE24_RUBRIC_SHA256
VAULTS = (("oz24", 10, 1), ("sm24", 0, 0))


def rounding_intervals(result):
    by_fact = {}
    for row in result["checks"]:
        if row["package"] != "vault":
            continue
        for key, reading in row.get("observations", {}).items():
            if key in by_fact and by_fact[key] != reading["value"]:
                raise Blocked("contradictory_vault_observations")
            by_fact[key] = reading["value"]
    rows = []
    for name, virtual_shares, virtual_assets in VAULTS:
        def value(key):
            return by_fact[name + "-" + key]

        supplied = value("assets-after-deposit") - value("assets-before-deposit")
        withdrawn = value("assets-before-withdraw") - value("assets-after-withdraw")
        redeemed = value("shares-before-redeem") - value("shares-after-redeem")
        operations = (
            ("deposit", "floor", value("deposit-minted"),
             supplied * Fraction(value("shares-before-deposit") + virtual_shares,
                                 value("assets-before-deposit") + virtual_assets)),
            ("withdraw", "ceil", value("withdraw-burned"),
             withdrawn * Fraction(value("shares-before-withdraw") + virtual_shares,
                                  value("assets-before-withdraw") + virtual_assets)),
            ("redeem", "floor", value("redeem-paid"),
             redeemed * Fraction(value("assets-before-redeem") + virtual_assets,
                                 value("shares-before-redeem") + virtual_shares)),
        )
        for operation, rounding, quantity, rational in operations:
            within = quantity <= rational < quantity + 1 if rounding == "floor" else quantity - 1 < rational <= quantity
            rows.append({"vault": name, "operation": operation, "rounding": rounding,
                         "observed": quantity, "rational": str(rational), "matched": within})
    return rows


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            graded = verification_suite.grade(ROOT, lambda job: assessment.report(queue, job), RUBRIC_SHA256)
        analysis = graded.pop("analysis")
        graded["rounding_intervals"] = rounding_intervals(analysis)
        if args.details:
            graded["analysis"] = analysis
        else:
            graded["status_counts"] = analysis["status_counts"]
        print(json.dumps(graded, sort_keys=True))
        return 1 if graded["differences"] or not all(row["matched"] for row in graded["rounding_intervals"]) else 0
    except (Blocked, KeyError, TypeError, ValueError, OSError, ZeroDivisionError):
        print('{"status":"blocked","code":"portfolio_or_reference_evidence_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
