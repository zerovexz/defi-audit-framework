"""Exact educational reference; no candidate or execution dependency.
Targets are normalized sqrt prices, not scaled integer units. No floats.
Snapshot mapping: price and sqrt_price_units are {n,d} exact rationals;
direction_code is none=0/up=1/down=2; active_position/liquidity describe
continuation in that direction. At 2, a new direction reselects ownership.
reserves exclude fees; custody includes both. credits[owner][asset] are
claimable fees; wallets exclude custody. positions describe fixed shares.
build_reference returns JSON-compatible actions, full transition records,
and 63 nonnegative scalar expectations checked against fixed constants.
Rejected operations raise Rejected; their certificates describe planning,
not an executed transfer. Initialization has no preceding Pool state.
"""
from copy import deepcopy
from fractions import Fraction

POSITIONS = {'A': {'lower': 1, 'upper': 2, 'liquidity': 1200, 'shares': 1200},
             'B': {'lower': 2, 'upper': 3, 'liquidity': 2400, 'shares': 2400}}
ASSETS = ('X', 'Y')


def rat(value):
    value = Fraction(value)
    return {'n': value.numerator, 'd': value.denominator}


def invariant(condition):
    if not condition:
        raise AssertionError('reference invariant failed')


class Rejected(ValueError):
    def __init__(self, code, certificates=None):
        super().__init__(code)
        self.code = code
        self.certificates = deepcopy(certificates or [])


def natural(value, name):
    if type(value) is not int or value < 0:
        raise Rejected('invalid_' + name)
    return value


def target_fraction(value):
    if type(value) not in (int, str, Fraction):
        raise Rejected('invalid_target')
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError):
        raise Rejected('invalid_target') from None


def owner_at(price, direction):
    if price < 2:
        return 'A'
    if price > 2:
        return 'B'
    return 'B' if direction == 'up' else 'A'


def conservation(snapshot):
    return int(all(
        sum(w[a] for w in snapshot['wallets'].values()) + snapshot['custody'][a] == 30000
        and snapshot['custody'][a] == snapshot['reserves'][a] + snapshot['fees'][a]
        and sum(c[a] for c in snapshot['credits'].values()) == snapshot['fees'][a]
        for a in ASSETS))


class Pool:
    def __init__(self):
        self._s = {
            'price': Fraction(3, 2), 'direction': 'none',
            'active_position': 'A', 'active_liquidity': 1200,
            'reserves': {'X': 600, 'Y': 600}, 'fees': {'X': 0, 'Y': 0},
            'credits': {'A': {'X': 0, 'Y': 0}, 'B': {'X': 0, 'Y': 0}},
            'wallets': {'A': {'X': 9800, 'Y': 9400},
                        'B': {'X': 9600, 'Y': 10000},
                        'T': {'X': 10000, 'Y': 10000}},
            'custody': {'X': 600, 'Y': 600}}
        self._check(self._s)

    @staticmethod
    def _check(s):
        invariant(Fraction(1) <= s['price'] <= Fraction(3))
        invariant(s['direction'] in ('none', 'up', 'down'))
        selected = owner_at(s['price'], s['direction'])
        invariant(s['active_position'] == selected)
        invariant(s['active_liquidity'] == POSITIONS[selected]['liquidity'])
        amounts = list(s['reserves'].values()) + list(s['fees'].values())
        amounts += list(s['custody'].values())
        for group in (s['wallets'], s['credits']):
            amounts += [v for account in group.values() for v in account.values()]
        invariant(all(type(v) is int and v >= 0 for v in amounts))
        invariant(conservation(s) == 1)

    def snapshot(self):
        s = deepcopy(self._s)
        price = s['price']
        s['price'] = rat(price)
        s['sqrt_price_units'] = rat(price * 1000000)
        s['direction_code'] = {'none': 0, 'up': 1, 'down': 2}[s['direction']]
        s['positions'] = deepcopy(POSITIONS)
        s['asset_totals'] = {a: sum(w[a] for w in s['wallets'].values())
                             + s['custody'][a] for a in ASSETS}
        return s

    def move(self, target, gross, min_out=0):
        s = deepcopy(self._s)
        target = target_fraction(target)
        gross = natural(gross, 'gross')
        min_out = natural(min_out, 'min_out')
        if not 1 <= target <= 3:
            raise Rejected('out_of_range')
        if target == s['price']:
            raise Rejected('zero_movement')
        direction = 'up' if target > s['price'] else 'down'
        input_asset, output_asset = ('Y', 'X') if direction == 'up' else ('X', 'Y')
        p, certificates, crossings = s['price'], [], []
        while p != target:
            owner = owner_at(p, direction)
            liquidity = POSITIONS[owner]['liquidity']
            if direction == 'up':
                q = min(target, Fraction(POSITIONS[owner]['upper']))
                ideal_in = liquidity * (q - p)
                ideal_out = liquidity * (1 / p - 1 / q)
            else:
                q = max(target, Fraction(POSITIONS[owner]['lower']))
                ideal_in = liquidity * (1 / q - 1 / p)
                ideal_out = liquidity * (p - q)
            invariant(q != p and ideal_in > 0 and ideal_out > 0)
            charge = (ideal_in.numerator + ideal_in.denominator - 1) // ideal_in.denominator
            paid = ideal_out.numerator // ideal_out.denominator
            invariant((charge - 1) * ideal_in.denominator < ideal_in.numerator
                      <= charge * ideal_in.denominator)
            invariant(paid * ideal_out.denominator <= ideal_out.numerator
                      < (paid + 1) * ideal_out.denominator)
            certificates.append({
                'owner': owner, 'liquidity': liquidity, 'from': rat(p), 'to': rat(q),
                'ideal_input': rat(ideal_in), 'ideal_output': rat(ideal_out),
                'charged_input': charge, 'paid_output': paid,
                'input_dust': rat(charge - ideal_in),
                'output_dust': rat(ideal_out - paid)})
            if q == 2:
                crossings.append({'boundary': 2, 'direction': direction,
                                  'from_position': owner,
                                  'to_position': 'B' if direction == 'up' else 'A'})
            p = q
        charged = sum(c['charged_input'] for c in certificates)
        output = sum(c['paid_output'] for c in certificates)
        fee, allocated = gross // 100, 0
        for index, c in enumerate(certificates):
            final = index == len(certificates) - 1
            ideal_share = Fraction(fee * c['charged_input'], charged)
            share = fee - allocated if final else ideal_share.numerator // ideal_share.denominator
            c.update({'fee': share, 'proportional_fee': rat(ideal_share),
                      'fee_rule': 'remainder' if final else 'floor'})
            allocated += share
        if gross - fee != charged:
            raise Rejected('wrong_gross', certificates)
        if output <= 0 or output < min_out:
            raise Rejected('slippage', certificates)
        if s['wallets']['T'][input_asset] < gross:
            raise Rejected('insufficient_funds', certificates)
        if s['reserves'][output_asset] < output:
            raise Rejected('insufficient_reserves', certificates)
        s['wallets']['T'][input_asset] -= gross
        s['wallets']['T'][output_asset] += output
        s['custody'][input_asset] += gross
        s['custody'][output_asset] -= output
        s['reserves'][input_asset] += charged
        s['reserves'][output_asset] -= output
        s['fees'][input_asset] += fee
        for c in certificates:
            s['credits'][c['owner']][input_asset] += c['fee']
        s['price'], s['direction'] = target, direction
        s['active_position'] = owner_at(target, direction)
        s['active_liquidity'] = POSITIONS[s['active_position']]['liquidity']
        self._check(s)
        result = {'accepted': True, 'direction': direction, 'input_asset': input_asset,
                  'output_asset': output_asset, 'gross': gross, 'net_input': charged,
                  'fee': fee, 'output': output, 'certificates': certificates,
                  'crossings': crossings}
        self._s = s
        return result

    def claim(self, actor, asset, amount):
        s = deepcopy(self._s)
        if type(actor) is not str or actor not in s['credits']:
            raise Rejected('invalid_actor')
        if type(asset) is not str or asset not in ASSETS:
            raise Rejected('invalid_asset')
        amount = natural(amount, 'amount')
        if amount > s['credits'][actor][asset]:
            raise Rejected('overclaim')
        s['credits'][actor][asset] -= amount
        s['fees'][asset] -= amount
        s['custody'][asset] -= amount
        s['wallets'][actor][asset] += amount
        self._check(s)
        result = {'accepted': True, 'actor': actor, 'asset': asset, 'amount': amount}
        self._s = s
        return result


def build_reference():
    actions = [{'id': 'init', 'operation': 'initialize', 'arguments': {}}]
    for ident, target, gross, minimum in [
            ('up_to_2', '2', 606, 0), ('up_to_2_5', '2.5', 1212, 0),
            ('reverse', '1.25', 606, 0), ('rounded', '1.4', 181, 0),
            ('reject_range', '0.9', 181, 0), ('reject_same', '1.4', 181, 0),
            ('reject_gross', '1.5', 120, 0), ('reject_slippage', '1.5', 121, 58)]:
        actions.append({'id': ident, 'operation': 'move',
                        'arguments': {'target': target, 'gross': gross, 'min_out': minimum}})
    for ident, actor, asset, amount in [
            ('reject_overclaim', 'A', 'X', 5), ('claim_a_x', 'A', 'X', 4),
            ('claim_a_y', 'A', 'Y', 7), ('claim_b_x', 'B', 'X', 2),
            ('claim_b_y', 'B', 'Y', 12), ('repeat_a_x', 'A', 'X', 4),
            ('repeat_a_y', 'A', 'Y', 7), ('repeat_b_x', 'B', 'X', 2),
            ('repeat_b_y', 'B', 'Y', 12)]:
        actions.append({'id': ident, 'operation': 'claim',
                        'arguments': {'actor': actor, 'asset': asset, 'amount': amount}})
    errors = {'reject_range': 'out_of_range', 'reject_same': 'zero_movement',
              'reject_gross': 'wrong_gross', 'reject_slippage': 'slippage',
              'reject_overclaim': 'overclaim', 'repeat_a_x': 'overclaim',
              'repeat_a_y': 'overclaim', 'repeat_b_x': 'overclaim', 'repeat_b_y': 'overclaim'}
    pool, states, records = None, [], {}
    for action in actions:
        ident = action['id']
        before = None if pool is None else pool.snapshot()
        try:
            if action['operation'] == 'initialize':
                pool = Pool()
                result = {'accepted': True}
            else:
                result = getattr(pool, action['operation'])(**action['arguments'])
        except Rejected as error:
            result = {'accepted': False, 'error': error.code,
                      'certificates': error.certificates}
        after = pool.snapshot()
        if ident in errors:
            invariant(not result['accepted'] and result['error'] == errors[ident])
            invariant(before == after)
        else:
            invariant(result['accepted'])
        record = {'id': ident, 'before': before, 'after': after, 'result': result}
        states.append(record)
        records[ident] = record
    expected = []

    def sample(symbol, actual, wanted):
        invariant(type(wanted) is int and wanted >= 0 and actual == wanted)
        expected.append({'symbol': symbol, 'expected': wanted})

    def read(ident, path):
        value = records[ident]
        for key in path.split('.'):
            value = value[int(key)] if isinstance(value, list) else value[key]
        return value

    for ident, path, wanted in [
            ('init', 'after.sqrt_price_units.n', 1500000),
            ('init', 'after.active_liquidity', 1200),
            ('init', 'after.reserves.X', 600), ('init', 'after.reserves.Y', 600),
            ('up_to_2', 'after.sqrt_price_units.n', 2000000),
            ('up_to_2', 'after.active_liquidity', 2400),
            ('up_to_2', 'after.direction_code', 1),
            ('up_to_2', 'after.reserves.X', 400), ('up_to_2', 'after.reserves.Y', 1200),
            ('up_to_2', 'after.fees.Y', 6), ('up_to_2', 'after.credits.A.Y', 6),
            ('up_to_2', 'result.output', 200),
            ('up_to_2_5', 'after.sqrt_price_units.n', 2500000),
            ('up_to_2_5', 'after.active_liquidity', 2400),
            ('up_to_2_5', 'after.reserves.X', 160), ('up_to_2_5', 'after.reserves.Y', 2400),
            ('up_to_2_5', 'after.fees.Y', 18), ('up_to_2_5', 'after.credits.B.Y', 12),
            ('up_to_2_5', 'result.output', 240),
            ('reverse', 'after.sqrt_price_units.n', 1250000),
            ('reverse', 'after.active_liquidity', 1200),
            ('reverse', 'after.direction_code', 2),
            ('reverse', 'after.reserves.X', 760), ('reverse', 'after.reserves.Y', 300),
            ('reverse', 'after.fees.X', 6), ('reverse', 'after.credits.A.X', 4),
            ('reverse', 'after.credits.B.X', 2), ('reverse', 'result.output', 2100),
            ('rounded', 'after.sqrt_price_units.n', 1400000),
            ('rounded', 'after.reserves.X', 658), ('rounded', 'after.reserves.Y', 480),
            ('rounded', 'after.fees.Y', 19), ('rounded', 'after.credits.A.Y', 7),
            ('rounded', 'result.output', 102),
            ('rounded', 'result.certificates.0.output_dust.n', 6),
            ('rounded', 'result.certificates.0.output_dust.d', 7),
            ('claim_a_x', 'result.amount', 4), ('claim_a_y', 'result.amount', 7),
            ('claim_b_x', 'result.amount', 2), ('claim_b_y', 'result.amount', 12)]:
        sample(ident + '.' + path, read(ident, path), wanted)
    sample('init.conservation', conservation(records['init']['after']), 1)
    for ident in errors:
        sample(ident + '.rejected', int(not records[ident]['result']['accepted']), 1)
    final = states[-1]['after']
    for actor, x, y in [('A', 9804, 9407), ('B', 9602, 10012), ('T', 9936, 10101)]:
        for asset, wanted in [('X', x), ('Y', y)]:
            sample('final.wallets.' + actor + '.' + asset, final['wallets'][actor][asset], wanted)
    for asset in ASSETS:
        sample('final.fees.' + asset, final['fees'][asset], 0)
    sample('final.conservation', conservation(final), 1)
    sample('final.credits_match', int(all(sum(c[a] for c in final['credits'].values())
                                        == final['fees'][a] for a in ASSETS)), 1)
    sample('rejections.unchanged', int(all(records[i]['before'] == records[i]['after']
                                         for i in errors)), 1)
    sample('reverse.first_owner_B', int(read('reverse', 'result.certificates.0.owner') == 'B'), 1)
    sample('reverse.second_owner_A', int(read('reverse', 'result.certificates.1.owner') == 'A'), 1)
    invariant(len(expected) == 63 and len(expected) <= 64)
    return {'schema': 1, 'actions': actions, 'states': states, 'expected': expected}
