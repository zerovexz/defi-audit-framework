"""Run the pinned upstream two-coin CurveSim pool against approved local balances."""
import json
from pathlib import Path
import sys

sys.path.insert(0, "/packages/curvesim")
from curvesim.pool.stableswap.pool import CurvePool


def exchange(case):
    pool = CurvePool(A=case["amp"], D=[case["reserve"]] * 2, n=2,
                     fee=case["fee"], admin_fee=case["admin"])
    coin = case["coin"]
    received, fee = pool.exchange(coin, 1 - coin, case["amount"])
    return {"case": case["id"], "received": received, "fee": fee,
            "balances": pool.balances, "admin": pool.admin_balances}


if __name__ == "__main__":
    data = json.loads(Path("/models/pool-fees.json").read_bytes())
    print(json.dumps({"observations": [exchange(case) for case in data["cases"]]}))
