"""Compare SALib Sobol estimates with exact conditional-variance arithmetic."""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import isclose, isfinite
from pathlib import Path

from amm_worker import measured


PROFILE = Path("/models/liq-sensitivity.json")
ENTRY = Path("/salib_entry.py")
VENDORED = Path("/packages/salib/sobol_estimators.py")
PROPERTY = "I25-MULTIVARIATE-LIQUIDITY"
FACTORS = ("withdrawal", "reserve", "backstop")


def mean(values):
    return sum(values, Fraction()) / len(values)


def variance(values):
    center = mean(values)
    return mean([(value - center) ** 2 for value in values])


def exact(profile):
    if (profile["schema"] != 1 or profile["profile"] != "independent-binary-liquidity"
            or tuple(profile["factors"]) != FACTORS or profile["unit"] != "settlement-unit"
            or any(type(value) is not int or not 0 <= value <= 1000 for value in profile["low"] + profile["high"])
            or len(profile["low"]) != 3 or len(profile["high"]) != 3
            or any(a >= b for a, b in zip(profile["low"], profile["high"], strict=True))):
        raise ValueError("invalid_sensitivity_domain")
    inputs = list(product(*(zip(profile["low"], profile["high"], strict=True))))
    values = {row: max(row[0] - sum(row[1:]), 0) for row in inputs}
    dispersion = variance(list(values.values()))
    if dispersion == 0:
        raise ValueError("constant_sensitivity_domain")

    def conditional_variance(positions):
        groups = defaultdict(list)
        for key, outcome in values.items():
            groups[tuple(key[position] for position in positions)].append(outcome)
        return variance([mean(group) for group in groups.values()])

    indices = {}
    monotone = []
    for index, name in enumerate(FACTORS):
        others = [axis for axis in range(3) if axis != index]
        indices[name] = (conditional_variance([index]) / dispersion,
                         1 - conditional_variance(others) / dispersion)
        for lower in (key for key in values if key[index] == profile["low"][index]):
            higher = lower[:index] + (profile["high"][index],) + lower[index + 1:]
            monotone.append(values[lower] <= values[higher] if index == 0 else values[higher] <= values[lower])
    return list(values.values()), indices, monotone


def execute(invoke):
    if not all(path.is_file() for path in (PROFILE, ENTRY, VENDORED)):
        return {"tool": "salib", "status": "unavailable", "code": "optional_runtime_missing"}
    outcome = measured(invoke, "salib", ("/bin/python3.12", "-I", "-S", "-B", str(ENTRY)), 5)
    if outcome["status"] != "completed" or outcome["exit_code"] != 0:
        return dict(outcome, status="timed_out" if outcome["status"] == "timed_out" else "failed",
                    code="sensitivity_execution_incomplete")
    try:
        raw = PROFILE.read_bytes()
        scenarios, reference, monotone = exact(json.loads(raw))
        result = json.loads(outcome["stdout"])
        rows = result["factors"]
        if ([row["factor"] for row in rows] != list(FACTORS) or result["pairs"] != 64
                or result["scenarios"] != scenarios or result["numpy"] != "2.2.6"):
            raise ValueError
        checks = []
        for row in rows:
            expected = reference[row["factor"]]
            values = [row["first"], row["total"]]
            matched = all(type(value) is float and isfinite(value) and isclose(value, target, rel_tol=0, abs_tol=1e-12)
                          for value, target in zip(values, expected, strict=True))
            checks.append({"property": PROPERTY, "factor": row["factor"], "matched": matched,
                           "first": values[0], "total": values[1],
                           "exact_first": str(expected[0]), "exact_total": str(expected[1])})
        ranking = sorted(FACTORS, key=lambda x: next(row["first"] for row in checks if row["factor"] == x), reverse=True)
        reference_ranking = sorted(FACTORS, key=lambda x: reference[x][0], reverse=True)
        ok = (all(row["matched"] for row in checks) and all(monotone)
              and ranking == reference_ranking and len(set(pair[0] for pair in reference.values())) == 3
              and min(scenarios) == 0 and max(scenarios) == 60)
        return dict(outcome, status="completed" if ok else "failed",
                    code="finite_sensitivity_verified" if ok else "sensitivity_reference_disagreement",
                    version="SALib 1.5.2 estimators / NumPy 2.2.6",
                    specification_sha256=sha256(raw).hexdigest(),
                    checks=checks, model={"ranking": ranking, "scenarios": scenarios, "pairs": result["pairs"],
                                           "monotone_controls": len(monotone), "monotone_matched": sum(monotone),
                                           "largest_shortfall": max(scenarios), "smallest_shortfall": min(scenarios)})
    except (ValueError, KeyError, TypeError, OSError):
        return dict(outcome, status="failed", code="sensitivity_record_unverified")
