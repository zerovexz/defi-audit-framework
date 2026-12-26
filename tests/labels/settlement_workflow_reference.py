"""Independent state-transition reference for the reviewed queued settlement scenario."""
from collections import deque


FIELDS = ('cash', 'liability', 'credit-a', 'credit-b', 'credit-c', 'received-a', 'received-b', 'received-c', 'completed')


def expected():
    credit = [60, 40, 30]
    received = [0, 0, 0]
    claims, queue = [], deque()
    cash, liability, complete, head = 130, 0, 0, 0
    rows = []

    def add(name, value):
        rows.append((name, value))

    def snapshot(stage):
        assert cash == sum(credit) + liability
        assert cash + sum(received) == 130
        for field, value in zip(FIELDS, [cash, liability, *credit, *received, complete]):
            add(stage + '-' + field, value)

    def request(who, amount):
        nonlocal liability
        if amount <= 0 or amount > credit[who]:
            return False
        credit[who] -= amount
        liability += amount
        claims.append([who, amount, 'pending'])
        queue.append(len(claims) - 1)
        return True

    def cancel(identity):
        nonlocal liability
        who, amount, state = claims[identity]
        if state != 'pending':
            return False
        credit[who] += amount
        liability -= amount
        claims[identity][2] = 'cancelled'
        return True

    def settle(limit, ready, fail_a=False):
        nonlocal cash, liability, complete, head
        paid = 0
        if not ready:
            return paid
        for _ in range(min(limit, len(queue))):
            identity = queue.popleft()
            head += 1
            who, amount, state = claims[identity]
            if state != 'pending':
                continue
            if who == 0 and fail_a:
                queue.append(identity)
                continue
            cash -= amount
            liability -= amount
            received[who] += amount
            complete += 1
            claims[identity][2] = 'paid'
            paid += 1
        return paid

    for who, amount in enumerate((20, 15, 10)):
        assert request(who, amount)
    snapshot('reserved')
    add('excess-request-accepted', int(request(0, 100)))
    assert cancel(2)
    snapshot('refunded')
    add('repeated-refund-accepted', int(cancel(2)))
    add('outage-first-paid', settle(2, False))
    add('outage-second-paid', settle(1, False))
    add('outage-head', head)
    snapshot('outage')
    add('recovery-first-paid', settle(2, True, True))
    snapshot('partial')
    add('failed-claim-consumed', int(claims[0][2] == 'paid'))
    add('failed-receiver-credit', received[0])
    add('recovered-paid', settle(2, True))
    snapshot('recovered')
    assert request(2, 7)
    add('new-claim-paid', settle(1, True))
    snapshot('closed')
    assert len(rows) == 64
    return rows
