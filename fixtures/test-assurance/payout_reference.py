"""Project-owned reference for synthetic FIFO claims paid from integer cash."""


def allocate(budget, demands):
    remaining = budget
    payments = [0] * len(demands)
    for claim in range(len(demands)):
        take = min(remaining, demands[claim])
        payments[claim] = take
        remaining -= take
    return tuple(payments), remaining
