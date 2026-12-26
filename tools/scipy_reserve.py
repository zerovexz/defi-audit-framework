"""Solve the bounded settlement feasibility profile with the shipped HiGHS runtime."""
import json
import os
from pathlib import Path
import sys


def solve(case, linprog):
    haircut = [value / 10000 for value in case["factor_bp"]]
    eligible = [value * scale for value, scale in zip(case["liquid"], haircut)]
    result = linprog(
        c=[1, 1],
        A_ub=[[-1, 0], [0, -1], [1, 1]],
        b_ub=[eligible[0] - case["need"][0], eligible[1] - case["need"][1], case["pool"]],
        bounds=[(0, None), (0, None)],
        method="highs",
        options={"parallel": False, "threads": 1},
    )
    row = {"id": case["id"], "status": int(result.status)}
    if result.success:
        row["allocation"] = result.x.tolist()
        row["allocated"] = float(result.fun)
    return row


if __name__ == "__main__":
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"
    sys.path.insert(0, "/packages/scipy")
    import scipy
    from scipy.optimize import linprog

    profile = json.loads(Path("/models/portfolio.json").read_bytes())
    print(json.dumps({"version": scipy.__version__, "rows": [solve(case, linprog) for case in profile["cases"]]},
                     allow_nan=False))
