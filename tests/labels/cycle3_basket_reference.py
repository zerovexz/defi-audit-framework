"""Separate policy and exact integer/Fraction labels; reads no implementation or execution."""
from fractions import Fraction


SCENARIOS = {
    'dust-recovery': {'a': 20, 'b': 30, 'credits': [40, 30], 'requests': [30, 25], 'loss_b': 15},
    'surplus-recovery': {'a': 8, 'b': 24, 'credits': [24, 16], 'requests': [15, 12], 'loss_b': 9},
}
FIELDS = ('reserve-a', 'reserve-b', 'supply', 'pending', 'paid-a', 'paid-b', 'loss')
STAGES = ('opening', 'queued', 'shock', 'first', 'second', 'recovery', 'closed', 'final')


def expected(scenario):
    config = SCENARIOS[scenario]
    assets = [config['a'], config['b']]
    prices = [Fraction(2), Fraction(1)]
    supply = sum(config['credits'])
    paid = [0, 0]
    pending = config['requests'][:]
    rows = []
    recovery = 0
    loss_b = 0

    def record(label, value):
        assert type(value) is int and value >= 0
        rows.append((label, value))

    def snapshot(stage, requests_exist=True):
        backing = sum(amount * price for amount, price in zip(assets, prices))
        loss = int(max(Fraction(supply) - backing, 0))
        outstanding = sum(pending) if requests_exist else 0
        for label, value in zip(FIELDS, [*assets, supply, outstanding, *paid, loss]):
            record(stage + '-' + label, value)
        assert assets[0] + paid[0] == config['a']
        assert assets[1] + paid[1] == config['b'] - loss_b + recovery
        assert supply + sum(amount * price for amount, price in zip(paid, prices)) == sum(config['credits'])

    def deliver():
        nonlocal supply
        identity = next((i for i, amount in enumerate(pending) if amount), None)
        if identity is None:
            return 0
        owed = pending[identity]
        # Independent finite optimization: B-first policy is lexicographic, then A.
        b, a = max((b, a) for b in range(assets[1] + 1) for a in range(assets[0] + 1)
                   if b * prices[1] + a * prices[0] <= owed)
        delivered = int(a * prices[0] + b * prices[1])
        assets[0] -= a
        assets[1] -= b
        paid[0] += a
        paid[1] += b
        pending[identity] -= delivered
        supply -= delivered
        return delivered

    snapshot('opening', False)
    snapshot('queued')
    loss_b = config['loss_b']
    assets[1] -= loss_b
    snapshot('shock')
    record('first-delivered', deliver())
    snapshot('first')
    record('second-delivered', deliver())
    snapshot('second')
    assets[1] += 6
    recovery += 6
    snapshot('recovery')
    record('recovered-first-delivered', deliver())
    record('recovered-second-delivered', deliver())
    snapshot('closed')
    record('excess-request-accepted', 0)
    assets[1] += 4
    recovery += 4
    snapshot('final')
    assert len(rows) == 61 and not any(pending)
    return rows
