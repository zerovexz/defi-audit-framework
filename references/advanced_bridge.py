"""Local integer policy reference; manually authored expectations follow below."""
from copy import deepcopy

CAP = 1_000_000
ORIGIN, DESTINATION, DELAY, SUPPLY = 11, 22, 2, 200
ARITY = {'lock': 3, 'deliver': 4, 'advance': 1, 'finalize': 2,
         'invalidate': 1, 'resume': 0, 'activate': 1, 'burn': 1, 'redeem': 1}


class _Reject(Exception):
    pass


def _require(condition, reason):
    if not condition:
        raise _Reject(reason)


class Reference:
    def __init__(self):
        self.tick, self.paused = 0, False
        self.wallets, self.escrow = [100, 100], 0
        # Stored receipt fields: status, owner, amount, nonce, lock tick.
        self.receipts = [[0] * 5 for _ in range(2)]
        self.seen = [False, False]
        self.quarantine, self.active = [0, 0], [0, 0]
        self._check()

    def snapshot(self):
        q, a = sum(self.quarantine), sum(self.active)
        out = [self.tick, int(self.paused), ORIGIN, DESTINATION, DELAY, SUPPLY,
               *self.wallets, self.escrow, q, a, q + a]
        for i, receipt in enumerate(self.receipts):
            out.extend(receipt + [int(self.seen[i]), self.quarantine[i], self.active[i]])
        out.append(sum(r[2] for r in self.receipts if r[0] == 5))
        return out

    def _check(self):
        s = self.snapshot()
        assert len(s) == 29
        assert all(type(v) is int and 0 <= v <= CAP for v in s)
        assert type(self.paused) is bool and all(type(v) is bool for v in self.seen)
        assert sum(self.wallets) + self.escrow == SUPPLY
        for i, (st, owner, amount, nonce, locked) in enumerate(self.receipts):
            assert 0 <= st <= 7
            if st == 0:
                assert self.receipts[i] == [0] * 5 and not self.seen[i]
            else:
                assert owner < 2 and 0 < amount <= CAP
                assert nonce == i + 1 and locked <= self.tick
                if st == 1:
                    assert not self.seen[i]
                elif st <= 6:
                    assert self.seen[i]
                if 3 <= st <= 6:
                    assert self.tick >= locked + DELAY
            assert self.quarantine[i] == (amount if st in (2, 3) else 0)
            assert self.active[i] == (amount if st == 4 else 0)
        assert self.escrow == sum(r[2] for r in self.receipts if 1 <= r[0] <= 5)
        for owner in range(2):
            assert self.wallets[owner] + sum(r[2] for r in self.receipts
                   if 1 <= r[0] <= 5 and r[1] == owner) == 100
        undelivered = sum(r[2] for r in self.receipts if r[0] == 1)
        assert self.escrow == undelivered + s[9] + s[10] + s[28]
        assert s[11] == s[9] + s[10] <= self.escrow

    def _step(self, operation):
        _require(type(operation) is dict and set(operation) == {'kind', 'args', 'authorized'}, 'input')
        _require(type(operation['authorized']) is bool, 'input')
        _require(operation['authorized'], 'unauthorized')
        kind, args = operation['kind'], operation['args']
        _require(type(kind) is str and kind in ARITY, 'input')
        _require(type(args) is list and len(args) == ARITY[kind], 'input')
        for j, value in enumerate(args):
            if kind == 'finalize' and j == 1:
                _require(type(value) is bool, 'input')
            else:
                _require(type(value) is int and 0 <= value <= CAP, 'range')
        if kind not in ('advance', 'resume'):
            i = args[0]
            _require(i < 2, 'id')
            r = self.receipts[i]
        if kind in ('lock', 'deliver', 'finalize', 'activate'):
            _require(not self.paused, 'paused')
        if kind == 'lock':
            owner, amount = args[1:]
            _require(r[0] == 0, 'status')
            _require(owner < 2, 'account')
            _require(amount > 0, 'amount')
            _require(self.wallets[owner] >= amount, 'funds')
            self.wallets[owner] -= amount
            self.escrow += amount
            self.receipts[i] = [1, owner, amount, i + 1, self.tick]
        elif kind == 'deliver':
            _require(r[0] == 1, 'status')
            _require(args[1:3] == [ORIGIN, DESTINATION], 'domains')
            _require(args[3] == r[3], 'nonce')
            _require(not self.seen[i], 'seen')
            self.quarantine[i] += r[2]
            self.seen[i], r[0] = True, 2
        elif kind == 'advance':
            _require(args[0] > 0 and self.tick + args[0] <= CAP, 'tick')
            self.tick += args[0]
        elif kind == 'finalize':
            _require(r[0] == 2, 'status')
            _require(args[1], 'canonical')
            _require(self.tick >= r[4] + DELAY, 'age')
            r[0] = 3
        elif kind == 'invalidate':
            _require(r[0] in (1, 2), 'status')
            if r[0] == 2:
                self.quarantine[i] -= r[2]
            self.wallets[r[1]] += r[2]
            self.escrow -= r[2]
            r[0], self.paused = 7, True
        elif kind == 'resume':
            _require(self.paused, 'not_paused')
            self.paused = False
        elif kind == 'activate':
            _require(r[0] == 3, 'status')
            self.active[i] += self.quarantine[i]
            self.quarantine[i], r[0] = 0, 4
        elif kind == 'burn':
            _require(r[0] == 4, 'status')
            self.active[i] -= r[2]
            r[0] = 5
        elif kind == 'redeem':
            _require(r[0] == 5, 'status')
            self.escrow -= r[2]
            self.wallets[r[1]] += r[2]
            r[0] = 6

    def apply(self, operation):
        before, trial = self.snapshot(), deepcopy(self)
        accepted, reason = True, 'ok'
        try:
            trial._step(operation)
            trial._check()
            assert all(not old or new for old, new in zip(self.seen, trial.seen))
        except _Reject as error:
            accepted, reason = False, str(error)
        else:
            self.__dict__ = trial.__dict__
        self._check()
        after = self.snapshot()
        assert accepted or after == before
        return {'input': deepcopy(operation), 'accepted': accepted,
                'before': before, 'after': after, 'reason': reason}

    def replay(self, inputs):
        """Apply inputs sequentially to this instance; return complete action rows."""
        return [self.apply(operation) for operation in inputs]


def _scenario(name, initial, cases):
    # Serialization only: no transition calculations or Reference calls.
    rows, before = [], list(initial)
    for kind, args, authorized, accepted, after, reason in cases:
        after = list(after)
        assert len(before) == len(after) == 29
        assert accepted or before == after
        rows.append({'input': {'kind': kind, 'args': list(args), 'authorized': authorized},
                     'accepted': accepted, 'before': before[:], 'after': after[:], 'reason': reason})
        before = after
    return {'id': name, 'actions': rows, 'initial': list(initial)}


def build_reference():
    # Independently handwritten complete snapshots: globals | receipt0 | receipt1 | liability.
    a0 = [0,0,11,22,2,200,100,100,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0]
    a1 = [0,0,11,22,2,200,60,100,40,0,0,0, 1,0,40,1,0,0,0,0, 0,0,0,0,0,0,0,0, 0]
    a2 = [0,0,11,22,2,200,60,100,40,40,0,40, 2,0,40,1,0,1,40,0, 0,0,0,0,0,0,0,0, 0]
    a3 = [0,1,11,22,2,200,100,100,0,0,0,0, 7,0,40,1,0,1,0,0, 0,0,0,0,0,0,0,0, 0]
    a4 = [0,0,11,22,2,200,100,100,0,0,0,0, 7,0,40,1,0,1,0,0, 0,0,0,0,0,0,0,0, 0]
    a5 = [0,0,11,22,2,200,100,70,30,0,0,0, 7,0,40,1,0,1,0,0, 1,1,30,2,0,0,0,0, 0]
    a6 = [0,0,11,22,2,200,100,70,30,30,0,30, 7,0,40,1,0,1,0,0, 2,1,30,2,0,1,30,0, 0]
    a7 = [2,0,11,22,2,200,100,70,30,30,0,30, 7,0,40,1,0,1,0,0, 2,1,30,2,0,1,30,0, 0]
    a8 = [2,0,11,22,2,200,100,70,30,30,0,30, 7,0,40,1,0,1,0,0, 3,1,30,2,0,1,30,0, 0]
    a9 = [2,0,11,22,2,200,100,70,30,0,30,30, 7,0,40,1,0,1,0,0, 4,1,30,2,0,1,0,30, 0]
    a10 = [2,0,11,22,2,200,100,70,30,0,0,0, 7,0,40,1,0,1,0,0, 5,1,30,2,0,1,0,0, 30]
    a11 = [2,0,11,22,2,200,100,100,0,0,0,0, 7,0,40,1,0,1,0,0, 6,1,30,2,0,1,0,0, 0]
    b1 = [0,0,11,22,2,200,40,100,60,0,0,0, 1,0,60,1,0,0,0,0, 0,0,0,0,0,0,0,0, 0]
    b2 = [0,0,11,22,2,200,40,100,60,60,0,60, 2,0,60,1,0,1,60,0, 0,0,0,0,0,0,0,0, 0]
    b3 = [1,0,11,22,2,200,40,100,60,60,0,60, 2,0,60,1,0,1,60,0, 0,0,0,0,0,0,0,0, 0]
    b4 = [2,0,11,22,2,200,40,100,60,60,0,60, 2,0,60,1,0,1,60,0, 0,0,0,0,0,0,0,0, 0]
    b5 = [2,0,11,22,2,200,40,100,60,60,0,60, 3,0,60,1,0,1,60,0, 0,0,0,0,0,0,0,0, 0]
    b6 = [2,0,11,22,2,200,40,100,60,0,60,60, 4,0,60,1,0,1,0,60, 0,0,0,0,0,0,0,0, 0]
    b7 = [2,0,11,22,2,200,40,80,80,0,60,60, 4,0,60,1,0,1,0,60, 1,1,20,2,2,0,0,0, 0]
    b8 = [2,1,11,22,2,200,40,100,60,0,60,60, 4,0,60,1,0,1,0,60, 7,1,20,2,2,0,0,0, 0]
    b9 = [3,1,11,22,2,200,40,100,60,0,60,60, 4,0,60,1,0,1,0,60, 7,1,20,2,2,0,0,0, 0]
    b10 = [3,1,11,22,2,200,40,100,60,0,0,0, 5,0,60,1,0,1,0,0, 7,1,20,2,2,0,0,0, 60]
    b11 = [3,1,11,22,2,200,100,100,0,0,0,0, 6,0,60,1,0,1,0,0, 7,1,20,2,2,0,0,0, 0]
    b12 = [3,0,11,22,2,200,100,100,0,0,0,0, 6,0,60,1,0,1,0,0, 7,1,20,2,2,0,0,0, 0]
    rollback = _scenario('tentative-rollback-recovery', a0, [
        ('lock', [0,0,0], True, False, a0, 'amount'),
        ('lock', [0,0,1000001], True, False, a0, 'range'),
        ('lock', [2,0,10], True, False, a0, 'id'),
        ('lock', [0,0,40], False, False, a0, 'unauthorized'),
        ('lock', [0,0,40], True, True, a1, 'ok'),
        ('deliver', [0,12,22,1], True, False, a1, 'domains'),
        ('deliver', [0,11,23,1], True, False, a1, 'domains'),
        ('deliver', [0,11,22,2], True, False, a1, 'nonce'),
        ('advance', [1000001], True, False, a1, 'range'),
        ('deliver', [0,11,22,1], True, True, a2, 'ok'),
        ('invalidate', [0], True, True, a3, 'ok'),
        ('lock', [1,1,30], True, False, a3, 'paused'),
        ('resume', [], True, True, a4, 'ok'),
        ('deliver', [0,11,22,1], True, False, a4, 'status'),
        ('lock', [0,0,10], True, False, a4, 'status'),
        ('lock', [1,1,30], True, True, a5, 'ok'),
        ('deliver', [1,11,22,2], True, True, a6, 'ok'),
        ('advance', [2], True, True, a7, 'ok'),
        ('finalize', [1,True], True, True, a8, 'ok'),
        ('activate', [1], True, True, a9, 'ok'),
        ('burn', [1], True, True, a10, 'ok'),
        ('redeem', [1], True, True, a11, 'ok'),
        ('redeem', [1], True, False, a11, 'status'),
    ])
    finality = _scenario('finality-paused-exits-recovery', a0, [
        ('lock', [0,0,60], True, True, b1, 'ok'),
        ('deliver', [0,11,22,1], True, True, b2, 'ok'),
        ('activate', [0], True, False, b2, 'status'),
        ('advance', [1], True, True, b3, 'ok'),
        ('finalize', [0,True], True, False, b3, 'age'),
        ('advance', [1], True, True, b4, 'ok'),
        ('finalize', [0,False], True, False, b4, 'canonical'),
        ('finalize', [0,True], True, True, b5, 'ok'),
        ('invalidate', [0], True, False, b5, 'status'),
        ('activate', [0], True, True, b6, 'ok'),
        ('redeem', [0], True, False, b6, 'status'),
        ('lock', [1,1,20], True, True, b7, 'ok'),
        ('invalidate', [1], True, True, b8, 'ok'),
        ('advance', [1], True, True, b9, 'ok'),
        ('burn', [0], True, True, b10, 'ok'),
        ('redeem', [0], True, True, b11, 'ok'),
        ('resume', [], True, True, b12, 'ok'),
        ('deliver', [0,11,22,1], True, False, b12, 'status'),
        ('activate', [0], True, False, b12, 'status'),
    ])
    scenarios = [rollback, finality]
    assert sum(len(s['actions']) for s in scenarios) == 42
    return {'schema': 1, 'scenarios': scenarios, 'limitations': []}
