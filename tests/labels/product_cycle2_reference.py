"""Separate expectation authoring; never reads runtime artifacts or implementation source."""
LIMIT = 2**64 - 1


def vyper():
    cash, first, second, funding = 110, 70, 65, 30
    after_first = cash - first
    after_funding = after_first + funding
    final = after_funding - second
    assert after_first < second <= after_funding
    return [cash, first, second, 1, after_first, first, 0, 0, after_first, 0, second,
            after_funding, 1, final, second, 0, 0, final, cash + funding]


def reserve():
    cash, debt, payment = 90, 60, 25
    return [cash, debt, 0, cash - payment, debt - payment, payment, 0,
            cash - payment, debt - payment, payment]


def native():
    return {'reserve-payout': ('committed', [65, 28, 7]),
            'rejected-prefix': ('rejected', [12, 4, 1]),
            'cancelled-batch': ('cancelled', [32, 7, 2]),
            'overflow-prefix': ('rejected', [3, LIMIT - 1, 0]),
            'bad-account': ('rejected', [8, 5, 3]),
            'success-boundary': ('committed', [0, LIMIT, 1])}
