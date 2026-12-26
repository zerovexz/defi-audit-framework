"""Independent exact policy replay; never imports candidate implementations."""
from copy import deepcopy
from math import isqrt
import random

FAMILIES = ('weighted', 'stable', 'range', 'perp', 'flash', 'oracle')
INITIAL = {
    'weighted': [2700,1350,2700,1350,5000,5000,600,300,300,300,0,0,0,0,0,0],
    'stable': [2000,2000,2000,2000,5000,5000,1000,1000,1000,1000,0,0,0,0,80,0],
    'range': [4,1800,3000,30000,10000,100000,0,0,0,0,0,0,0,0,0,0],
    'perp': [80,70,90,25,0,0,0,4,5,3,100,100,1000,0,0,0],
    'flash': [300,300,300,500,400,0,0,0,0,0,0,0,0,0,0,0],
    'oracle': [1000,1000,1000,100,100,100,0,0,0,1000,100,100,100,100,100,2],
}


class Rejected(ValueError):
    pass


def require(condition):
    if not condition:
        raise Rejected('policy_guard')


def ceil(a, b):
    require(a >= 0 and b > 0)
    return (a + b - 1) // b


def invariant(x, y, amp):
    d = x + y
    for _ in range(255):
        product = ((d*d // (2*x))*d) // (2*y)
        nxt = ((2*amp*(x+y)+2*product)*d) // ((2*amp-1)*d+3*product)
        if abs(nxt-d) <= 1:
            return nxt
        d = nxt
    raise Rejected('invariant_nonconvergence')


def stable_out(x, y, net, amp):
    d = invariant(x, y, amp)
    new_x = x + net
    c = ((d*d // (2*new_x))*d) // (4*amp)
    b = new_x + d // (2*amp)
    value = d
    for _ in range(255):
        nxt = (value*value+c) // (2*value+b-d)
        if abs(nxt-value) <= 1:
            return y-nxt-1
        value = nxt
    raise Rejected('output_nonconvergence')


def pool(s, family, who, op, amount, aux):
    supply = s[8]+s[9]
    if op in (0,1):
        require(who < 2 and aux == 0 and amount > 0)
        if op == 0:
            require(amount <= 200)
            amounts = [ceil(s[6+i]*amount, supply) for i in (0,1)]
            for i, value in enumerate(amounts):
                require(s[2*who+i] >= value)
                s[2*who+i] -= value; s[6+i] += value
            s[8+who] += amount
        else:
            require(amount <= s[8+who] and supply > amount)
            amounts = [s[6+i]*amount//supply for i in (0,1)]
            for i, value in enumerate(amounts):
                s[6+i] -= value; s[2*who+i] += value
            s[8+who] -= amount
    elif op == 2:
        require(who == 2 and 2 <= amount <= 400 and aux in (0,1))
        fee = ceil(amount, 100)
        net = amount-fee
        x, y = s[6+aux], s[7-aux]
        if family == 'stable':
            output = stable_out(x, y, net, s[14])
        elif aux == 0:
            output = y*((x+net)**2-x*x)//(x+net)**2
        else:
            # x is Y reserve and y is X reserve in this direction.
            ratio_n, ratio_d = y*y*x, x+net
            root = isqrt(ratio_n//ratio_d)
            if root*root*ratio_d < ratio_n:
                root += 1
            output = y-root
        require(0 < output < y and s[4+aux] >= amount)
        s[4+aux] -= amount; s[5-aux] += output
        s[6+aux] += net; s[7-aux] -= output
        first = fee*s[8]//supply
        s[10+aux] += first; s[12+aux] += fee-first
        if family == 'weighted':
            s[14+aux] += fee
    elif op == 3:
        require(who < 2 and aux in (0,1) and 0 < amount <= s[10+2*who+aux])
        s[10+2*who+aux] -= amount; s[2*who+aux] += amount
        if family == 'weighted':
            require(s[14+aux] >= amount)
            s[14+aux] -= amount
        else:
            s[15] += amount
    else:
        require(family == 'stable' and op == 4 and who == 2 and aux == 0 and 1 <= amount <= 500)
        s[14] = amount


def ranges(s, who, op, amount, aux):
    if op == 1:
        require(who < 3 and aux in (0,1) and 0 < amount <= s[8+2*who+aux])
        s[8+2*who+aux] -= amount; s[6+aux] -= amount; s[14+aux] += amount
        return
    require(op == 0 and who == 3 and 2 <= amount <= 9 and amount != s[0] and 1 <= aux <= 100000)
    bands = [(2,4,1200,[900,300,0]), (4,6,1800,[300,900,600]), (6,9,900,[0,300,600])]
    up = amount > s[0]
    price, gross_total = s[0], 0
    while price != amount:
        lower, upper, liquidity, weights = (next(b for b in bands if b[0] <= price < b[1])
            if up else next(b for b in bands if b[0] < price <= b[1]))
        target = min(amount, upper) if up else max(amount, lower)
        delta = abs(target-price)
        net = liquidity*delta if up else ceil(liquidity*delta, price*target)
        output = liquidity*delta//(price*target) if up else liquidity*delta
        asset = 1 if up else 0
        fee = ceil(net,100)
        gross_total += net+fee
        require(gross_total <= aux and s[4+asset] >= net+fee and s[3-asset] >= output)
        s[4+asset] -= net+fee; s[5-asset] += output
        s[2+asset] += net; s[3-asset] -= output; s[6+asset] += fee
        positive = [i for i, weight in enumerate(weights) if weight]
        remaining = fee
        for lp in positive:
            share = remaining if lp == positive[-1] else fee*weights[lp]//liquidity
            s[8+2*lp+asset] += share; remaining -= share
        price = target
    s[0] = price
    s[1] = 1200 if price < 4 else 1800 if price < 6 else 900


def perps(s, who, op, amount, aux):
    require(aux == 0)
    if op in (0,1):
        require(who == 3 and 1 <= amount <= (200 if op == 0 else 5))
        if op == 0:
            s[10] = amount
        else:
            for i in range(3):
                due = s[7+i]*amount
                taken = min(s[i], due)
                s[i] -= taken; s[12] += taken; s[14] += taken; s[4+i] += due-taken
        return
    require(who < 3)
    quantity, mark = s[7+who], s[10]
    pnl = quantity*(mark-s[11])
    equity = s[who]+pnl-s[4+who]
    maintenance = ceil(quantity*mark,10)
    if op == 2:
        require(amount == 0 and quantity > 0 and equity < maintenance)
        if pnl < 0:
            loss = -pnl
            own = min(s[who], loss)
            cover = min(s[3], loss-own)
            s[who] -= own; s[3] -= cover; s[12] += own+cover
            s[4+who] += loss-own-cover
        else:
            require(s[12] >= pnl)
            s[12] -= pnl; s[who] += pnl
        keeper = min(s[3],quantity*mark//100)
        s[3] -= keeper; s[13] += keeper; s[7+who] = 0
    elif op == 3:
        require(0 < amount <= s[who] and equity-amount >= maintenance)
        s[who] -= amount; s[15] += amount
    elif op == 4:
        require(0 < amount <= min(s[who],s[4+who]))
        s[who] -= amount; s[4+who] -= amount; s[12] += amount
    else:
        raise Rejected('operation')


def flash(s, who, op, amount, aux):
    require(who < 3 and amount > 0)
    if op < 3:
        require(aux in (0,1))
        book, claim = 3+aux, 5+3*aux+who
        if op == 0:
            require(amount <= 300 and s[who] >= amount)
            s[who] -= amount; s[book] += amount; s[claim] += amount
        elif op == 1:
            require(s[claim] >= amount and s[book] >= amount)
            s[claim] -= amount; s[book] -= amount; s[who] += amount
        else:
            require(s[claim] >= amount and s[book] >= amount)
            s[claim] -= amount; s[book] -= amount
            s[4-aux] += amount; s[5+3*(1-aux)+who] += amount
    else:
        require(op == 3 and 2 <= amount <= 200 and aux in range(4))
        principals = [amount,amount//2]
        fees = [ceil(value,100) for value in principals]
        for i, value in enumerate(principals):
            require(s[3+i] >= value)
            s[3+i] -= value; s[who] += value; s[13+i] = value+fees[i]
        for i in (1,0):
            repayment = s[13+i] - int(aux == i+1)
            require(s[who] >= repayment)
            s[who] -= repayment; s[3+i] += repayment; s[13+i] -= repayment
            s[11+i] += fees[i]
            if i == 1:
                require(aux != 3)
        require(s[13] == s[14] == 0)
        s[15] += 1


def oracle(s, who, op, amount, aux):
    if op == 0:
        require(who == 3 and aux == 0 and s[14] <= amount <= 1000)
        s[14] = amount
        return
    if op == 1:
        timestamp, feed = divmod(aux,2)
        require(who == 3 and 1 <= amount <= 1000 and timestamp <= 1000)
        s[10+2*feed],s[11+2*feed] = amount,timestamp
        return
    require(who < 3 and aux == 0 and amount > 0)
    if op == 4:
        require(amount <= min(s[who],s[6+who]))
        s[who] -= amount; s[6+who] -= amount; s[9] += amount
        return
    selected = next((i for i in (0,1) if s[10+2*i] > 0 and s[11+2*i] <= s[14]
                     and s[14]-s[11+2*i] <= 10), None)
    require(selected is not None)
    price = s[10+2*selected]
    if op == 2:
        require(amount <= 1000 and s[6+who]+amount <= s[3+who]*price//200 and s[9] >= amount)
        s[6+who] += amount; s[who] += amount; s[9] -= amount
    else:
        require(op == 3 and amount <= s[3+who] and s[6+who] <= (s[3+who]-amount)*price//200)
        s[3+who] -= amount
    s[15] = selected


def transition(family, before, arguments):
    if family not in FAMILIES or len(before) != 16 or len(arguments) != 4:
        raise ValueError('reference_shape')
    if any(type(n) is not int or not 0 <= n < 2**64 for n in before+arguments):
        raise ValueError('reference_domain')
    state = deepcopy(before)
    try:
        if family in ('weighted','stable'):
            pool(state,family,*arguments)
        else:
            {'range':ranges,'perp':perps,'flash':flash,'oracle':oracle}[family](state,*arguments)
        require(all(0 <= n < 2**64 for n in state))
    except Rejected:
        return False, before.copy()
    return True, state


def actions(family, *, seed=80471, random_steps=48):
    initial = {
        'weighted': [(2,2,101,0),(0,0,71,0),(2,2,97,1),(1,1,59,0),(0,3,1,0),(1,3,1,1),
                     (2,2,400,0),(0,1,100,0),(2,2,2,1),(1,0,1,0),(1,3,1,0)],
        'stable': [(2,2,201,0),(0,0,71,0),(2,4,1,0),(2,2,199,1),(1,1,59,0),(0,3,1,0),
                   (2,4,500,0),(2,2,400,0),(1,3,1,1),(2,4,81,0),(0,1,100,0)],
        'range': [(3,0,9,100000),(3,0,2,100000),(3,0,6,1),(3,0,6,100000),
                  (0,1,1,1),(1,1,1,0),(2,1,1,1),(3,0,4,100000),(3,0,3,100000),
                  (3,0,8,100000),(0,1,500,1),(3,0,9,100000)],
        'perp': [(3,0,70,0),(0,2,0,0),(1,2,0,0),(2,2,0,0),(0,3,1,0),
                 (3,0,100,0),(3,1,5,0),(1,4,1,0),(3,0,105,0),(2,3,1,0)],
        'flash': [(0,0,91,0),(1,0,74,1),(0,2,33,0),(2,3,101,0),(1,3,80,1),
                  (0,3,99,2),(2,3,100,3),(0,1,17,1),(1,2,31,1),(1,1,12,0),
                  (2,3,200,0),(0,3,2,0),(1,1,44,1)],
        'oracle': [(0,2,50,0),(3,0,111,0),(1,2,1,0),(3,1,80,221),(1,2,40,0),
                   (3,1,200,244),(0,2,1,0),(3,0,122,0),(0,2,20,0),(3,0,133,0),
                   (0,4,1,0),(2,2,1,0),(3,1,60,266),(0,3,1,0),(3,1,100,267),
                   (1,2,1,0),(3,0,143,0),(2,2,50,0),(3,0,144,0),(2,2,1,0)],
    }[family]
    rng = random.Random(seed)
    result = list(initial)
    for _ in range(random_steps):
        if family in ('weighted','stable'):
            op = rng.randrange(5 if family == 'stable' else 4)
            who = 2 if op in (2,4) else rng.randrange(3)
            result.append((who,op,rng.choice([0,1,2,7,31,99,100,101,199,200,201,399,400,500]),
                           rng.randrange(2) if op in (2,3) else 0))
        elif family == 'range':
            result.append((3,0,rng.randrange(2,10),rng.choice([1,100,1000,100000])) if rng.randrange(3)
                          else (rng.randrange(3),1,rng.choice([1,2,5,100]),rng.randrange(2)))
        elif family == 'perp':
            op = rng.randrange(5)
            result.append((3 if op < 2 else rng.randrange(3),op,
                           rng.choice([69,70,79,80,99,100,101,120]) if op == 0 else
                           rng.randrange(1,6) if op == 1 else 0 if op == 2 else rng.choice([1,5,10]),0))
        elif family == 'flash':
            op = rng.randrange(4)
            result.append((rng.randrange(3),op,rng.choice([1,2,7,31,100,101,199,200,201,300]),
                           rng.randrange(4 if op == 3 else 2)))
        else:
            op = rng.randrange(5)
            result.append((3 if op < 2 else rng.randrange(3),op,
                           rng.choice([100,110,120,130,140,150,160,170]) if op == 0 else
                           rng.choice([40,60,80,100,120,200]) if op == 1 else rng.choice([1,10,25,50,51]),
                           2*rng.choice([0,100,110,120,140,160,180])+rng.randrange(2) if op == 1 else 0))
    # Invalid selectors and values exercise rejection without changing the specification.
    return [list(row) for row in result+[(9,0,1,0),(0,99,1,0),(0,0,0,0)]]


def build(family, *, seed=80471, random_steps=48):
    state = INITIAL[family].copy()
    rows = []
    for index, arguments in enumerate(actions(family,seed=seed,random_steps=random_steps),1):
        before = state.copy()
        accepted, state = transition(family,before,arguments)
        rows.append({'id':index,'arguments':arguments,'accepted':accepted,'before':before,'after':state.copy()})
    return {'schema':1,'family':family,'seed':seed,'initial':INITIAL[family].copy(),'actions':rows,
            'limits':['Finite integer educational policy; model participants are not authenticated external callers.',
                      'Seeded sequences plus explicit financial boundaries; no universal property or real market claim.']}
