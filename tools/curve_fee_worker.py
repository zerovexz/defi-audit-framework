"""Check StableSwap gross output bounds and fee conservation independently of CurveSim."""
from hashlib import sha256
import json
from pathlib import Path

from amm_worker import measured


MODEL = Path("/models/pool-fees.json")
ENTRY = Path("/curve_fee_entry.py")
PROPERTY = "G18-STABLESWAP-FEE-RECONCILIATION"
PRECISION = 10**10


def gross_bound(reserve, amount, amplification):
    # For equal starting reserves D = 2r exactly. Locate the first integer y whose
    # StableSwap polynomial is nonpositive without sharing the simulator's Newton step.
    d = 2 * reserve
    x = reserve + amount
    ann = 2 * amplification
    lower, upper = 0, reserve
    while upper - lower > 1:
        y = (lower + upper) // 2
        residual = d**3 + 4 * x * y * ((ann - 1) * d - ann * (x + y))
        if residual > 0:
            lower = y
        else:
            upper = y
    return reserve - upper


def assess(case, observed):
    reserve, amount, amp = (case[field] for field in ("reserve", "amount", "amp"))
    coin = case["coin"]
    gross = observed["received"] + observed["fee"]
    independent = gross_bound(reserve, amount, amp)
    # The reviewed integer recurrence and conservative output rounding can move the gross by at most two units
    # in the explicitly admitted corpus; the transfer and fee identities below require exact matches.
    fee = gross * case["fee"] // PRECISION
    admin = fee * case["admin"] // PRECISION
    balance = [reserve, reserve]
    balance[coin] += amount
    balance[1 - coin] += fee - admin - gross
    admin_balances = [0, 0]
    admin_balances[1 - coin] = admin
    ok = (case["id"] == observed["case"] and abs(gross - independent) <= 2 and
          observed["fee"] == fee and observed["balances"] == balance and observed["admin"] == admin_balances
          and 0 <= observed["received"] <= gross < reserve)
    return {"property": PROPERTY, "case": case["id"], "expected_gross_floor": independent,
            "gross_tolerance": 2, "expected_admin_fee": admin, "expected_balance": balance,
            "observed": observed, "matched": ok}


def execute(invoke):
    if not ENTRY.is_file() or not Path("/packages/curvesim/curvesim").is_dir():
        return {"tool": "curvesim", "status": "unavailable", "code": "optional_runtime_missing"}
    data = MODEL.read_bytes()
    row = measured(invoke, "curvesim", ("/bin/python3.12", "-I", "-S", "-B", str(ENTRY)), 5)
    row["specification_sha256"] = sha256(data).hexdigest()
    if row["status"] == "timed_out":
        return row
    if row["status"] != "completed" or row["exit_code"] != 0:
        return dict(row, status="failed", code="curvesim_execution_failed")
    try:
        cases = json.loads(data)["cases"]
        observed = json.loads(row["stdout"])["observations"]
        if len(observed) != len(cases):
            raise ValueError("unexpected number of CurveSim cases")
        checks = [assess(case, observation) for case, observation in zip(cases, observed)]
    except (ValueError, KeyError, TypeError, ArithmeticError):
        return dict(row, status="failed", code="curvesim_output_invalid")
    passed = all(check["matched"] for check in checks)
    return dict(row, status="completed" if passed else "failed",
                code="curve_fee_reconciliation_verified" if passed else "curve_fee_reconciliation_disagrees",
                version="CurveSim 0.5.0 / gmpy2 2.2.1", checks=checks)
