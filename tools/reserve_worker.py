"""Compare SciPy liquidity allocations with an independently stated exact reserve identity."""
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path

from amm_worker import measured


MODEL = Path("/models/portfolio.json")
ENTRY = Path("/scipy_reserve.py")
PROPERTY = "I17-RING-FENCED-LIQUIDITY"
TOLERANCE = 1e-8


def benefits(case):
    return [Fraction(units * factor, 10000) for units, factor in zip(case["liquid"], case["factor_bp"])]


def assess(case, observed):
    # A surplus in a segregated account cannot pay a different account's shortage.
    eligible = benefits(case)
    minimum = sum(max(need - reserve, 0) for need, reserve in zip(case["need"], eligible))
    funded = minimum <= case["pool"]
    matched = observed["id"] == case["id"] and observed["status"] == (0 if funded else 2)
    if matched and funded:
        allocation = observed["allocation"]
        total = observed["allocated"]
        matched = (len(allocation) == 2 and all(math.isfinite(value) for value in (*allocation, total))
                   and all(value >= -TOLERANCE for value in allocation)
                   and abs(total - sum(allocation)) <= TOLERANCE
                   and total <= case["pool"] + TOLERANCE
                   and abs(total - float(minimum)) <= TOLERANCE
                   and all(value + float(reserve) + TOLERANCE >= need
                           for value, reserve, need in zip(allocation, eligible, case["need"])))
    return {"property": PROPERTY, "case": case["id"], "exact_minimum": str(minimum),
            "expected_feasible": funded, "observed": observed, "matched": matched}


def execute(invoke):
    if not ENTRY.is_file() or not Path("/packages/scipy/scipy").is_dir():
        return {"tool": "scipy", "status": "unavailable", "code": "optional_runtime_missing"}
    data = MODEL.read_bytes()
    row = measured(invoke, "scipy", ("/bin/python3.12", "-I", "-S", "-B", str(ENTRY)), 8)
    row["specification_sha256"] = sha256(data).hexdigest()
    if row["status"] == "timed_out":
        return row
    if row["status"] != "completed" or row["exit_code"] != 0:
        return dict(row, status="failed", code="scipy_execution_failed")
    try:
        cases = json.loads(data)["cases"]
        result = json.loads(row["stdout"])
        if result["version"] != "1.16.3" or len(result["rows"]) != len(cases):
            raise ValueError("unexpected solver version or case count")
        checks = [assess(case, observed) for case, observed in zip(cases, result["rows"])]
    except (ValueError, KeyError, TypeError, OverflowError):
        return dict(row, status="failed", code="scipy_output_invalid")
    passed = all(check["matched"] for check in checks)
    return dict(row, status="completed" if passed else "failed",
                code="reserve_feasibility_verified" if passed else "financial_reference_disagreement",
                version="SciPy 1.16.3 / NumPy 2.2.6 / HiGHS", checks=checks)
