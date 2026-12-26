"""Independent integer monetary reference. No implementation or recorder imports."""
from fractions import Fraction
from math import ceil, floor


def settlement(pool, weights, principal, fee_bps, debt, collateral, stressed_price_bps):
    quantities = (pool, *weights, principal, debt, collateral)
    if (len(weights) != 3 or any(type(value) is not int or not 0 <= value < 2**64 for value in quantities)
            or any(type(rate) is not int or not 0 <= rate <= 10_000 for rate in (fee_bps, stressed_price_bps))):
        raise ValueError("outside settlement domain")
    total = sum(weights)
    if total == 0:
        raise ValueError("zero total weight")
    shares = tuple(floor(Fraction(weight, total) * pool) for weight in weights)
    minimum_due = ceil(principal * (1 + Fraction(fee_bps, 10_000)))
    marked_collateral = floor(Fraction(stressed_price_bps, 10_000) * collateral)
    unpaid = max(0, debt - marked_collateral)
    surplus = max(0, marked_collateral - debt)
    return (*shares, pool - sum(shares), minimum_due, marked_collateral, debt - unpaid, unpaid, surplus)
