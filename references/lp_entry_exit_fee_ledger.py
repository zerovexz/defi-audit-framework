"""Independent exact reference. Running this emits expectations, not observations."""
from copy import deepcopy
from fractions import Fraction
from math import isqrt
import json

LIMIT = 2**64 - 1
GATE = 'lp-entry-exit-fee-ledger'


class Rejected(Exception):
    pass


def require(condition):
    if not condition:
        raise Rejected('outside specified transaction domain')


def uint(value):
    require(type(value) is int and 0 <= value <= LIMIT)


def ceil_fraction(value):
    return -(-value.numerator // value.denominator)


def ceil_sqrt_fraction(value):
    assert value >= 0
    root = isqrt(value.numerator // value.denominator)
    return root + int(root * root * value.denominator < value.numerator)


def integral(value):
    value = Fraction(value)
    assert value.denominator == 1, 'measurement requires an integral value'
    return value.numerator


class Pool:
    def __init__(self):
        self.wallet = {actor: [30000, 30000] for actor in ('A', 'B', 'T')}
        self.reserve = [0, 0]
        self.vault = [0, 0]
        self.shares = {'A': 0, 'B': 0}
        self.supply = 0
        self.index = [Fraction(0), Fraction(0)]
        self.paid = {actor: [Fraction(0), Fraction(0)] for actor in self.shares}
        self.credit = {actor: [Fraction(0), Fraction(0)] for actor in self.shares}
        self.audit()

    def owed(self, actor, asset):
        return (self.credit[actor][asset]
                + self.shares[actor] * (self.index[asset] - self.paid[actor][asset]))

    def settle(self, actor):
        for asset in (0, 1):
            self.credit[actor][asset] = self.owed(actor, asset)
            self.paid[actor][asset] = self.index[asset]

    def audit(self):
        uint(self.supply)
        for value in self.reserve + self.vault + list(self.shares.values()):
            uint(value)
        for amounts in self.wallet.values():
            for value in amounts:
                uint(value)
        assert self.supply == sum(self.shares.values())
        assert all(index >= 0 for index in self.index)
        if self.supply:
            assert all(value > 0 for value in self.reserve)
        else:
            assert self.reserve == [0, 0]
        for actor in self.shares:
            for asset in (0, 1):
                assert self.credit[actor][asset] >= 0
                assert 0 <= self.paid[actor][asset] <= self.index[asset]
                assert self.owed(actor, asset) >= 0
        for asset in (0, 1):
            assert sum(self.owed(actor, asset) for actor in self.shares) == self.vault[asset]
            assert (sum(wallet[asset] for wallet in self.wallet.values())
                    + self.reserve[asset] + self.vault[asset]) == 90000

    def apply(self, operation, **arguments):
        # Commit only after the complete proposed state passes validation.
        methods = {
            'bootstrap': '_bootstrap', 'join': '_join', 'exit': '_exit',
            'swap': '_swap', 'claim': '_claim'
        }
        require(operation in methods)
        proposed = deepcopy(self)
        result = getattr(proposed, methods[operation])(**arguments)
        proposed.audit()
        self.__dict__ = proposed.__dict__
        return result

    def _bootstrap(self):
        require(self.supply == 0 and self.reserve == [0, 0])
        require(self.wallet['A'][0] >= 10000 and self.wallet['A'][1] >= 10000)
        for asset in (0, 1):
            self.wallet['A'][asset] -= 10000
            self.reserve[asset] = 10000
        self.shares['A'] = 100
        self.supply = 100
        return 100

    def _join(self, actor, q, dx, dy):
        require(actor in self.shares and self.supply > 0)
        for value in (q, dx, dy):
            uint(value)
        require(q > 0)
        deposits = [Fraction(value * q, self.supply) for value in self.reserve]
        require(all(value.denominator == 1 for value in deposits))
        required = [value.numerator for value in deposits]
        require([dx, dy] == required)
        require(all(self.wallet[actor][asset] >= required[asset] for asset in (0, 1)))
        self.settle(actor)
        for asset in (0, 1):
            self.wallet[actor][asset] -= required[asset]
            self.reserve[asset] += required[asset]
        self.shares[actor] += q
        self.supply += q
        return tuple(required)

    def _exit(self, actor, q):
        require(actor in self.shares)
        uint(q)
        require(0 < q <= self.shares[actor] and q < self.supply)
        outputs = [value * q // self.supply for value in self.reserve]
        require(all(value > 0 for value in outputs))
        self.settle(actor)
        self.shares[actor] -= q
        self.supply -= q
        for asset in (0, 1):
            self.reserve[asset] -= outputs[asset]
            self.wallet[actor][asset] += outputs[asset]
        return tuple(outputs)

    def _swap(self, actor, asset, gross, min_out=0):
        require(actor in self.wallet and type(asset) is int and asset in (0, 1))
        uint(gross)
        uint(min_out)
        require(gross > 0 and self.supply > 0)
        require(self.wallet[actor][asset] >= gross)
        fee = gross // 100
        net = gross - fee
        require(self.reserve[asset] + net <= LIMIT)
        x, y = self.reserve
        invariant = x * x * y
        if asset == 0:
            retained = ceil_fraction(Fraction(invariant, (x + net)**2))
            output = y - retained

            def resulting_k(amount):
                return (x + net)**2 * (y - amount)
        else:
            retained = ceil_sqrt_fraction(Fraction(invariant, y + net))
            output = x - retained

            def resulting_k(amount):
                return (x - amount)**2 * (y + net)
        require(0 < output < self.reserve[1 - asset] and output >= min_out)
        rounding = int(resulting_k(output) >= invariant
                       and resulting_k(output + 1) < invariant)
        assert rounding == 1
        self.wallet[actor][asset] -= gross
        self.wallet[actor][1 - asset] += output
        self.reserve[asset] += net
        self.reserve[1 - asset] -= output
        self.vault[asset] += fee
        self.index[asset] += Fraction(fee, self.supply)
        return output, fee, rounding

    def _claim(self, actor, dx, dy):
        require(actor in self.shares)
        uint(dx)
        uint(dy)
        require(dx + dy > 0)
        amounts = (dx, dy)
        require(all(amounts[asset] <= self.owed(actor, asset) for asset in (0, 1)))
        require(all(amounts[asset] <= self.vault[asset] for asset in (0, 1)))
        self.settle(actor)
        for asset in (0, 1):
            self.credit[actor][asset] -= amounts[asset]
            self.vault[asset] -= amounts[asset]
            self.wallet[actor][asset] += amounts[asset]
        return amounts


def build_reference():
    pool = Pool()
    rows = []

    def add(symbol, value):
        value = integral(value)
        assert 0 <= value < 2**256
        assert symbol not in {row['symbol'] for row in rows}
        rows.append({'symbol': symbol, 'expected': value})

    def rejected(symbol, operation, **arguments):
        before = deepcopy(pool.__dict__)
        try:
            pool.apply(operation, **arguments)
        except Rejected:
            assert pool.__dict__ == before, 'rejected transition changed complete state'
            pool.audit()
            add(symbol, 1)
        else:
            raise AssertionError('specified rejection was accepted')

    pool.apply('bootstrap')
    add('initial_supply', pool.supply)
    add('initial_reserve_x', pool.reserve[0])
    add('initial_reserve_y', pool.reserve[1])

    first_out, first_fee, first_rounding = pool.apply('swap', actor='T', asset=0, gross=1000)
    add('first_swap_out', first_out)
    add('first_swap_fee', first_fee)
    add('prejoin_a_fee_x', pool.owed('A', 0))

    deposit_x, deposit_y = pool.apply('join', actor='B', q=100, dx=10990, dy=8280)
    add('b_join_x', deposit_x)
    add('b_join_y', deposit_y)
    add('postjoin_supply', pool.supply)
    add('postjoin_a_fee_x', pool.owed('A', 0))
    add('postjoin_b_fee_x', pool.owed('B', 0))
    add('postjoin_reserve_x', pool.reserve[0])
    add('postjoin_reserve_y', pool.reserve[1])

    reverse_out, reverse_fee, reverse_rounding = pool.apply('swap', actor='T', asset=1, gross=1000)
    add('reverse_swap_out', reverse_out)
    add('reverse_swap_fee', reverse_fee)
    add('postreverse_reserve_x', pool.reserve[0])
    add('postreverse_reserve_y', pool.reserve[1])
    add('postreverse_a_fee_y', pool.owed('A', 1))
    add('postreverse_b_fee_y', pool.owed('B', 1))

    exit_x, exit_y = pool.apply('exit', actor='A', q=50)
    add('partial_exit_x', exit_x)
    add('partial_exit_y', exit_y)
    add('postexit_supply', pool.supply)
    add('postexit_a_shares', pool.shares['A'])
    add('postexit_b_shares', pool.shares['B'])
    add('postexit_a_fee_x', pool.owed('A', 0))
    add('postexit_a_fee_y', pool.owed('A', 1))

    third_out, third_fee, third_rounding = pool.apply('swap', actor='T', asset=0, gross=600)
    add('third_swap_out', third_out)
    add('third_swap_fee', third_fee)
    add('final_reserve_x', pool.reserve[0])
    add('final_reserve_y', pool.reserve[1])
    add('preclaim_a_fee_x', pool.owed('A', 0))
    add('preclaim_b_fee_x', pool.owed('B', 0))
    add('preclaim_a_fee_y', pool.owed('A', 1))
    add('preclaim_b_fee_y', pool.owed('B', 1))
    add('preclaim_vault_x', pool.vault[0])
    add('preclaim_vault_y', pool.vault[1])

    rejected('reject_zero_join', 'join', actor='B', q=0, dx=0, dy=0)
    rejected('reject_nonproportional_join', 'join', actor='B', q=1, dx=1, dy=1)
    rejected('reject_overexit', 'exit', actor='A', q=51)
    rejected('reject_slippage', 'swap', actor='T', asset=0, gross=100, min_out=LIMIT)
    rejected('reject_overclaim', 'claim', actor='A', dx=13, dy=5)
    rejected('reject_unfunded_swap', 'swap', actor='T', asset=0, gross=31000)

    a_x, a_y = pool.apply('claim', actor='A', dx=12, dy=5)
    add('a_claim_x', a_x)
    add('a_claim_y', a_y)
    b_x, b_y = pool.apply('claim', actor='B', dx=4, dy=5)
    add('b_claim_x', b_x)
    add('b_claim_y', b_y)
    rejected('reject_repeat_a', 'claim', actor='A', dx=1, dy=0)
    rejected('reject_repeat_b', 'claim', actor='B', dx=1, dy=0)

    add('final_vault_x', pool.vault[0])
    add('final_vault_y', pool.vault[1])
    add('final_liability_x', sum(pool.owed(actor, 0) for actor in pool.shares))
    add('final_liability_y', sum(pool.owed(actor, 1) for actor in pool.shares))
    for actor in ('A', 'B', 'T'):
        for asset, suffix in enumerate(('x', 'y')):
            add('final_wallet_' + actor.lower() + '_' + suffix, pool.wallet[actor][asset])
    for asset, suffix in enumerate(('x', 'y')):
        add('final_conservation_' + suffix,
            sum(wallet[asset] for wallet in pool.wallet.values())
            + pool.reserve[asset] + pool.vault[asset])
    add('first_swap_rounding', first_rounding)
    add('reverse_swap_rounding', reverse_rounding)
    add('third_swap_rounding', third_rounding)
    pool.audit()
    add('all_transitions_reconciled', 1)

    assert len(rows) == 64
    assert (first_out, reverse_out, exit_x, exit_y, third_out) == (1720, 628, 5338, 4387, 924)
    assert pool.reserve == [16608, 12239]
    assert pool.wallet == {'A': [25350, 24392], 'B': [19014, 21725], 'T': [29028, 31644]}
    assert pool.shares == {'A': 50, 'B': 100} and pool.supply == 150
    assert pool.vault == [0, 0]

    checks = []
    template = []
    for number, row in enumerate(rows, 1):
        symbol = row['symbol']
        property_name = symbol.upper().replace('_', '-')
        assert 2 <= len(property_name) <= 40
        checks.append({
            'property': property_name,
            'operator': 'equal',
            'origin': 'independent_reference',
            'symbol': symbol,
            'assumptions': 'Fixed 2:1 fixture; exact fee indices; segregated fees; observations independently recorded.',
            'requirement': GATE
        })
        # Null must be replaced by an independent observation, never by expected.
        template.append([number, None, row['expected'], 0, 0])
    specification = {
        'schema': 2,
        'checks': checks,
        'limitations': [
            'Finite educational fixture only; expected values are derived, not implementation observations.',
            'Reference operands must be pinned independently; null observation cells block comparison.',
            'No production assurance, final pool closure, unusual-token behavior or general rational-dust coverage.'
        ]
    }
    return {
        'schema': 1,
        'status': 'derived_not_observed',
        'requirement': GATE,
        'expected_measurements': rows,
        'relations_specification': specification,
        'unfilled_sample_template': template
    }


if __name__ == '__main__':
    print(json.dumps(build_reference(), indent=2))
