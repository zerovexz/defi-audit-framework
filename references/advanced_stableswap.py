"""Independent integer oracle; build and serialize before candidate execution."""
from copy import deepcopy

BOUND = 10**9
ANN = 200


class Reject(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Reject(reason)


def polynomial(d, x, y):
    return d**3 + 4*x*y*(ANN-1)*d - 4*x*y*ANN*(x+y)


def invariant(x, y, scope):
    assert x > 0 and y > 0
    lo, hi, steps = 0, x+y+1, 0
    while hi-lo > 1:
        steps += 1
        assert steps <= 128
        mid = (lo+hi)//2
        if polynomial(mid, x, y) <= 0:
            lo = mid
        else:
            hi = mid
    p, q = polynomial(lo, x, y), polynomial(lo+1, x, y)
    assert p <= 0 < q
    return lo, dict(kind='D', scope=scope, x=x, y=y, d=lo,
                    p_d=p, p_next=q, iterations=steps)


def output_reserve(d, u, old, scope):
    assert d > 0 and u > 0 and old > 0
    require(polynomial(d, u, old) <= 0, 'no output bracket')
    lo, hi, steps = 1, old, 0
    while lo < hi:
        steps += 1
        assert steps <= 128
        mid = (lo+hi)//2
        if polynomial(d, u, mid) <= 0:
            hi = mid
        else:
            lo = mid+1
    p, q = polynomial(d, u, lo-1), polynomial(d, u, lo)
    assert p > 0 and q <= 0
    return lo, dict(kind='z', scope=scope, d=d, input_reserve=u,
                    old_output=old, z=lo, p_previous=p, p_z=q,
                    quadratic=[-4*ANN*u, 4*u*((ANN-1)*d-ANN*u), d**3],
                    iterations=steps)


class Reference:
    def __init__(self):
        self.s = dict(init=0, S=0, r=[0, 0], f=[0, 0], h=[0, 0],
                      c=[[0, 0], [0, 0]], w=[[10000, 10000] for _ in range(3)],
                      p=[0, 0], allowance=[[BOUND, BOUND] for _ in range(3)])
        self.check()

    def measure(self, scope='snapshot'):
        s, certificates = self.s, []
        d = 0
        if s['init']:
            d, certificate = invariant(*s['r'], scope)
            certificates.append(certificate)
        fields = ([s['init'], 100, d, s['S']] + s['r'] + s['f'] + s['h']
                  + s['c'][0] + s['c'][1] + sum(s['w'], []) + s['p'] + [ANN])
        assert len(fields) == 23
        return fields, certificates

    def check(self):
        s = self.s
        values = ([s['init'], s['S']] + s['r'] + s['f'] + s['h'] + s['p']
                  + sum(s['c'], []) + sum(s['w'], []) + sum(s['allowance'], []))
        assert all(type(v) is int and 0 <= v < 2**256 for v in values)
        assert sum(s['h']) == s['S']
        for a in range(2):
            assert s['p'][a] == s['r'][a]+s['f'][a]
            assert s['c'][0][a]+s['c'][1][a] == s['f'][a]
            assert sum(w[a] for w in s['w'])+s['p'][a] == 30000
        if s['init']:
            assert s['S'] > 0 and min(s['r']) > 0
        else:
            assert s['S'] == 0 and s['r'] == s['f'] == s['p'] == [0, 0]

    def _pull(self, who, asset, amount):
        s = self.s
        require(s['w'][who][asset] >= amount, 'insufficient wallet')
        require(s['allowance'][who][asset] >= amount, 'insufficient allowance')
        s['w'][who][asset] -= amount
        s['allowance'][who][asset] -= amount
        s['p'][asset] += amount

    def _pay(self, who, asset, amount):
        s = self.s
        assert s['p'][asset] >= amount
        s['p'][asset] -= amount
        s['w'][who][asset] += amount

    def _d(self, certificates, scope):
        d, certificate = invariant(*self.s['r'], scope)
        certificates.append(certificate)
        return d

    def _execute(self, request, certificates):
        require(type(request) is dict, 'invalid request')
        require(set(request) == {'kind', 'args', 'actor'}, 'invalid request keys')
        kind, actor, args = request['kind'], request['actor'], request['args']
        authority = dict(bootstrap=('A',), join=('A', 'B'), swap=('T',),
                         exit=('A', 'B'), claim=('A', 'B'))
        require(type(kind) is str and kind in authority, 'unknown operation')
        require(type(actor) is str and actor in authority[kind], 'unauthorized')
        who, s = ('A', 'B', 'T').index(actor), self.s
        if kind == 'bootstrap':
            require(not s['init'], 'already initialized')
        else:
            require(s['init'] == 1, 'not initialized')
        names = dict(bootstrap=(), join=('amountX', 'amountY', 'minShares'),
                     swap=('inputAsset', 'grossInput', 'minOutput'),
                     exit=('shares', 'minX', 'minY'), claim=('asset', 'amount'))
        require(type(args) is dict and set(args) == set(names[kind]), 'invalid arguments')
        require(all(type(v) is int and 0 <= v <= BOUND for v in args.values()),
                'scalar outside admitted domain')
        if kind == 'bootstrap':
            self._pull(who, 0, 6000)
            self._pull(who, 1, 6000)
            s['r'] = [6000, 6000]
            d = self._d(certificates, 'bootstrap')
            assert d == 12000
            s['S'], s['h'][0], s['init'] = d, d, 1
        elif kind == 'join':
            amounts = [args['amountX'], args['amountY']]
            require(any(amounts), 'zero deposit')
            d0 = self._d(certificates, 'join opening')
            reserves = [s['r'][a]+amounts[a] for a in range(2)]
            d1, certificate = invariant(*reserves, 'join proposed')
            certificates.append(certificate)
            minted = s['S']*(d1-d0)//d0
            require(d1 > d0 and minted > 0, 'zero minted shares')
            require(minted >= args['minShares'], 'share slippage')
            for a in range(2):
                self._pull(who, a, amounts[a])
            s['r'] = reserves
            s['h'][who] += minted
            s['S'] += minted
        elif kind == 'swap':
            a, gross = args['inputAsset'], args['grossInput']
            require(a < 2 and gross > 0, 'invalid swap input')
            fee = (gross+99)//100
            net = gross-fee
            require(net > 0, 'zero net input')
            b, d = 1-a, self._d(certificates, 'swap opening')
            z, certificate = output_reserve(d, s['r'][a]+net, s['r'][b], 'swap target')
            certificate['input_asset'] = a
            certificates.append(certificate)
            out = s['r'][b]-z
            require(out > 0 and z > 0, 'no positive output')
            require(out >= args['minOutput'], 'output slippage')
            credit_a = fee*s['h'][0]//s['S']
            self._pull(who, a, gross)
            s['r'][a] += net
            s['r'][b] = z
            s['f'][a] += fee
            s['c'][0][a] += credit_a
            s['c'][1][a] += fee-credit_a
            self._pay(who, b, out)
            assert self._d(certificates, 'swap actual') >= d
        elif kind == 'exit':
            shares = args['shares']
            require(0 < shares < s['S'], 'not a partial supply exit')
            require(shares <= s['h'][who], 'insufficient shares')
            outputs = [r*shares//s['S'] for r in s['r']]
            require(min(outputs) > 0, 'zero exit output')
            require(outputs[0] >= args['minX'] and outputs[1] >= args['minY'],
                    'exit slippage')
            require(all(s['r'][a] > outputs[a] for a in range(2)), 'empty reserve')
            s['h'][who] -= shares
            s['S'] -= shares
            for a in range(2):
                s['r'][a] -= outputs[a]
                self._pay(who, a, outputs[a])
        else:
            a, amount = args['asset'], args['amount']
            require(a < 2 and amount > 0, 'invalid claim')
            require(amount <= s['c'][who][a], 'overclaim')
            s['c'][who][a] -= amount
            s['f'][a] -= amount
            self._pay(who, a, amount)

    def apply(self, request):
        before, certificates = self.measure('before')
        saved = deepcopy(self.s)
        try:
            self._execute(request, certificates)
        except Reject as error:
            self.s = saved
            accepted, reason = False, str(error)
        else:
            accepted, reason = True, 'accepted'
        self.check()
        after, final_certificates = self.measure('after')
        certificates.extend(final_certificates)
        if not accepted:
            assert self.s == saved and before == after
        return dict(input=deepcopy(request), accepted=accepted, before=before,
                    after=after, reason=reason, certificates=certificates)

    def replay(self, actions, verify=False):
        records = []
        for item in actions:
            recorded = 'input' in item
            result = self.apply(item['input'] if recorded else item)
            if verify and recorded:
                assert result == item, 'frozen reference mismatch'
            records.append(result)
        return records


def build_reference():
    r = Reference()
    initial, certificates = r.measure('initial')
    assert not certificates
    actions = []

    def add(kind, actor, accept=True, **args):
        result = r.apply(dict(kind=kind, args=args, actor=actor))
        assert result['accepted'] is accept
        actions.append(result)
        return result

    add('bootstrap', 'A')
    add('join', 'B', amountX=3000, amountY=0, minShares=0)
    first_swap = add('swap', 'T', inputAsset=0, grossInput=101, minOutput=0)
    z_certificate = next(c for c in first_swap['certificates'] if c['kind'] == 'z')
    assert z_certificate['p_z'] < 0
    add('swap', 'T', inputAsset=1, grossInput=1001, minOutput=0)

    # Select only from independent opening-state arithmetic, never candidate output.
    s = r.s
    burn = None
    for k in range(1, min(1000, s['h'][1]-1)+1):
        out = [v*k//s['S'] for v in s['r']]
        if min(out) <= 0:
            continue
        d, _ = invariant(s['r'][0]-out[0], s['r'][1]-out[1], 'burn selection')
        if d > s['S']-k:
            burn = k
            break
    assert burn is not None
    add('exit', 'B', shares=burn, minX=0, minY=0)

    d0, _ = invariant(*r.s['r'], 'join selection opening')
    amount = None
    for candidate in range(2500, 3000):
        d1, _ = invariant(r.s['r'][0], r.s['r'][1]+candidate, 'join selection proposed')
        if (r.s['S']*(d1-d0)) % d0:
            amount = candidate
            break
    assert amount is not None
    add('join', 'A', amountX=0, amountY=amount, minShares=0)
    assert any(r.s['f'][a]*r.s['h'][0]//r.s['S'] != r.s['c'][0][a]
               for a in range(2))
    add('swap', 'T', inputAsset=0, grossInput=307, minOutput=0)
    add('claim', 'A', asset=0, amount=1)
    add('claim', 'B', asset=1, amount=1)
    add('exit', 'B', shares=r.s['h'][1], minX=0, minY=0)
    assert r.s['h'][1] == 0 and r.s['S'] > 0 and r.s['c'][1][0] > 0
    add('claim', 'B', asset=0, amount=1)
    add('claim', 'A', asset=1, amount=1)
    add('swap', 'T', inputAsset=1, grossInput=102, minOutput=0)
    add('swap', 'T', accept=False, inputAsset=0, grossInput=1, minOutput=0)
    add('swap', 'T', accept=False, inputAsset=0, grossInput=100, minOutput=BOUND)
    add('exit', 'B', accept=False, shares=1, minX=0, minY=0)
    add('join', 'T', accept=False, amountX=1, amountY=0, minShares=0)
    add('claim', 'B', accept=False, asset=0, amount=r.s['c'][1][0]+1)
    add('exit', 'A', accept=False, shares=r.s['S'], minX=0, minY=0)

    expected = []
    for index, action in enumerate(actions):
        request = action['input']
        field = 12
        if request['kind'] == 'swap':
            field = 19 if request['args']['inputAsset'] == 0 else 18
        for slot in (2, 3, field):
            expected.append(dict(symbol=f'action_{index:02d}.after[{slot}]',
                                 expected=action['after'][slot]))
    assert len(actions) == 19 and len(expected) == 57
    return dict(schema=1, actions=actions, initial=initial, expected=expected,
                limitations=[
                    'Unexecuted mathematical oracle; no candidate measurements or assurance.',
                    'Fixed abstract roles/assets; constructor address checks are not modeled.',
                    'Allowances start at 1e9 per role/asset; shadow allowance debits are atomic.',
                    'Serialize this entire artifact before candidate execution; do not regenerate from observations.',
                    'Finite traces do not establish general correctness or economic robustness.'])
