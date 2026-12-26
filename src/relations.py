"""A bounded vocabulary for reviewing numeric evidence without running suite code."""
import re
from math import isqrt

from foundation import Blocked


def stable_d(x, y, amplification):
    """Bracket the exact two-reserve invariant using its monotone cubic."""
    if not (0 < x < 2**64 and 0 < y < 2**64 and 1 <= amplification <= 1_000):
        raise ValueError("outside the reviewed invariant domain")
    coefficient = 4 * amplification
    scale = 4 * x * y
    constant = coefficient * (x + y) * scale

    def residual(d):
        return d**3 + (coefficient - 1) * scale * d - constant

    lower, upper = 0, x + y + 1
    while upper - lower > 1:
        middle = (upper + lower) // 2
        if residual(middle) <= 0:
            lower = middle
        else:
            upper = middle
    return lower, residual(lower) == 0


def weighted_floor(x, y, net):
    """Greatest output that preserves the two-coin 2:1 invariant."""
    limit = 2**64 - 1
    if not (0 < x <= limit and 0 < y <= limit and 0 <= net <= limit - x):
        raise ValueError("outside the reviewed weighted invariant domain")
    invariant = x**2 * y
    next_scale = (x + net)**2
    lower, upper = 0, y
    while upper - lower > 1:
        middle = (lower + upper) // 2
        if next_scale * (y - middle) >= invariant:
            lower = middle
        else:
            upper = middle
    return lower


OPERATIONS = {
    "weighted_floor": weighted_floor,
    "equal": lambda a, b, c: a,
    "sum": lambda a, b, c: a + b,
    "difference": lambda a, b, c: a - b,
    "difference_of_sum": lambda a, b, c: a - b - c,
    "floor_mul_div": lambda a, b, c: a * b // c,
    "ceil_mul_div": lambda a, b, c: -(-a * b // c),
    "half_up_mul_div": lambda a, b, c: (a * b + c // 2) // c,
    "sqrt": lambda a, b, c: isqrt(a),
}
ORIGINS = {"benchmark_specification", "independent_reference", "calibration_control"}


def validate(value):
    if (not isinstance(value, dict) or set(value) != {"schema", "checks", "limitations"}
            or type(value["schema"]) is not int or value["schema"] not in (1, 2, 3, 4, 5, 6, 7, 8, 9)):
        raise Blocked
    checks = value["checks"]
    if not isinstance(checks, list) or not 1 <= len(checks) <= 64:
        raise Blocked
    limits = value["limitations"]
    if not isinstance(limits, list) or not 1 <= len(limits) <= 12 or not all(
            isinstance(text, str) and 1 <= len(text) <= 240 and text.isprintable() for text in limits):
        raise Blocked
    for spec in checks:
        fields = {"property", "operator", "origin", "symbol", "assumptions"}
        if value["schema"] >= 2:
            fields.add("requirement")
        if (not isinstance(spec, dict) or set(spec) != fields
                or not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{1,39}", spec["property"])
                or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,80}", spec["symbol"])
                or spec["operator"] not in (*OPERATIONS, "stable_d") or spec["origin"] not in ORIGINS
                or not isinstance(spec["assumptions"], str) or not 1 <= len(spec["assumptions"]) <= 240
                or not spec["assumptions"].isprintable()):
            raise Blocked
        if value["schema"] >= 2:
            binding = spec["requirement"]
            if binding is None and value["schema"] == 9:
                continue
            if not isinstance(binding, str) or not re.fullmatch(r"[a-z][a-z0-9-]{2,63}", binding):
                raise Blocked
    if len({spec["property"] for spec in checks}) != len(checks):
        raise Blocked
    return value


def compare(samples, specification):
    checks = specification["checks"]
    if len(samples) != len(checks):
        raise Blocked
    result = []
    for index, (sample, rule) in enumerate(zip(samples, checks), 1):
        if (not isinstance(sample, list) or len(sample) != 5 or sample[0] != index
                or any(type(cell) is not int or not 0 <= cell < 2**256 for cell in sample)):
            raise Blocked
        _, observed, a, b, c = sample
        try:
            if rule["operator"] == "stable_d":
                expected, exact = stable_d(a, b, c)
                bounds = [expected - int(exact), expected + 1]
                result.append(dict(rule, row=index, observed=observed, expected=expected,
                                   accepted_interval=bounds,
                                   verdict="match" if bounds[0] <= observed <= bounds[1] else "mismatch"))
                continue
            expected = OPERATIONS[rule["operator"]](a, b, c)
        except (ValueError, ZeroDivisionError):
            raise Blocked from None
        result.append(dict(rule, row=index, observed=observed, expected=expected,
                           verdict="match" if observed == expected else "mismatch"))
    return result
