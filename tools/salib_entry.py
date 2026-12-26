"""Evaluate the fixed liquidity profile with the reviewed SALib estimators."""
from itertools import product
import json
import os
from pathlib import Path
import sys

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
sys.path[:0] = ["/packages/scipy", "/packages/salib"]
import numpy as np
from sobol_estimators import first_order, total_order


def run(profile):
    vectors = list(product((0, 1), repeat=3))

    def shortage(vector):
        withdrawal, reserve, backstop = (profile["high" if bit else "low"][index] for index, bit in enumerate(vector))
        return max(withdrawal - reserve - backstop, 0)

    pairs = list(product(vectors, repeat=2))
    a = np.array([shortage(left) for left, _ in pairs], dtype=np.float64)
    b = np.array([shortage(right) for _, right in pairs], dtype=np.float64)
    if np.ptp(np.concatenate((a, b))) == 0:
        raise ValueError("sensitivity_is_undefined_for_constant_output")
    factors = []
    for axis, name in enumerate(profile["factors"]):
        mixed = np.array([shortage(left[:axis] + (right[axis],) + left[axis + 1:]) for left, right in pairs],
                         dtype=np.float64)
        factors.append({"factor": name, "first": float(first_order(a, mixed, b)),
                        "total": float(total_order(a, mixed, b))})
    return {"factors": factors, "scenarios": [shortage(vector) for vector in vectors],
            "pairs": len(pairs), "numpy": np.__version__}


if __name__ == "__main__":
    print(json.dumps(run(json.loads(Path("/models/liq-sensitivity.json").read_bytes())), allow_nan=False))
