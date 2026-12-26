"""Independent queue and unit reference for the supplemental original-source recorder."""
from collections import deque


def expected():
    rows = []
    def add(name, value):
        rows.append((name, value))
    credits, received = [40, 30, 20, 10], [0] * 4
    claims, waiting = [], deque()
    cash, head, completed = 100, 0, 0
    def liability():
        return sum(amount for _, amount, state in claims if state == 'pending')
    def ask(who, amount):
        credits[who] -= amount
        claims.append([who, amount, 'pending'])
        waiting.append(len(claims) - 1)
    def settle(bound, ready=True, failed=(0,)):
        nonlocal cash, head, completed
        if not ready:
            return 0
        done = 0
        original = len(waiting)
        for _ in range(min(bound, original)):
            identity = waiting.popleft(); head += 1
            who, amount, state = claims[identity]
            if state != 'pending':
                continue
            if who in failed:
                waiting.append(identity)
                continue
            cash -= amount; received[who] += amount; claims[identity][2] = 'paid'
            done += 1; completed += 1
        assert cash == sum(credits) + liability()
        assert cash + sum(received) == 100
        return done
    for who, amount in enumerate((12, 9, 6)):
        ask(who, amount)
    add('initial-liability', liability())
    add('first-outage-paid', settle(16, False)); add('first-outage-head', head)
    add('first-failed-paid', settle(1)); add('first-failed-head', head)
    add('first-failed-state', 0); add('first-failed-receipt', received[0]); add('first-failed-liability', liability())
    ask(3, 5)
    add('peer-b-paid', settle(1)); add('peer-b-receipt', received[1]); add('peer-b-liability', liability())
    add('second-outage-paid', settle(16, False)); add('second-outage-head', head); add('second-outage-liability', liability())
    add('peer-c-paid', settle(1)); add('peer-c-receipt', received[2])
    add('second-failed-paid', settle(1)); add('second-failed-head', head)
    add('late-peer-paid', settle(1)); add('late-peer-receipt', received[3])
    add('third-failed-paid', settle(1)); add('third-failed-liability', liability())
    add('nonowner-cancel-accepted', 0); add('paid-cancel-accepted', 0)
    credits[0] += claims[0][1]; claims[0][2] = 'cancelled'
    add('cancelled-state', 2); add('cancelled-liability', liability()); add('cancelled-credit', credits[0])
    add('cancelled-scan-paid', settle(1))
    ask(0, 7)
    add('new-failed-paid', settle(1)); add('new-failed-state', 0); add('new-failed-liability', liability())
    add('recovered-paid', settle(1, failed=())); add('recovered-receipt', received[0]); add('recovered-cash', cash)
    add('recovered-liability', liability()); add('recovered-completed', completed); add('repeat-paid', settle(16, failed=()))
    add('direct-deliver-accepted', 0); add('nonadmin-fund-accepted', 0); add('nonadmin-ready-accepted', 0)
    add('final-cash-plus-receipts', cash + sum(received)); add('final-credit-plus-liability', sum(credits) + liability())
    # A separate 18-entry queue: 17 refusing claims followed by one accepting peer.
    # The initial 16-scan budget cannot consume entries appended by those same failures.
    for name, value in [
        ('zero-limit-accepted', 0), ('large-limit-accepted', 0), ('invalid-limit-head', 0), ('invalid-limit-cash', 18),
        ('all-failing-paid', 0), ('all-failing-head', 16), ('all-failing-liability', 18), ('all-failing-receipt', 0),
        ('seventeenth-failed-paid', 0), ('seventeenth-failed-head', 17), ('bounded-peer-paid', 1), ('bounded-peer-receipt', 1),
        ('bounded-peer-liability', 17), ('recovered-batch-paid', 16), ('recovered-batch-head', 34), ('recovered-batch-liability', 1),
        ('last-batch-paid', 1), ('last-batch-head', 35), ('last-batch-cash', 0), ('last-batch-liability', 0),
        ('last-batch-completed', 18), ('last-batch-conservation', 18)]:
        add(name, value)
    assert len(rows) == 64
    return rows
