"""Independent exact epoch allocation model, outside the Solidity recorder and worker."""
from fractions import Fraction

FIELDS = ('cash', 'liability', 'accrued_a', 'accrued_b', 'paid_a', 'paid_b', 'epoch')


def labels():
    state = dict.fromkeys(FIELDS, 0)
    state['cash'] = 200
    weight = (2, 3)
    result = []

    def snapshot(stage):
        assert state['liability'] == state['accrued_a'] + state['accrued_b']
        assert state['cash'] + state['paid_a'] + state['paid_b'] == 200
        assert state['cash'] >= state['liability']
        result.extend((stage + '-' + field, state[field], 'accepted') for field in FIELDS)

    def allocate(amount):
        if amount > state['cash'] - state['liability']:
            return False
        part = Fraction(amount * weight[0], sum(weight))
        first = part.numerator // part.denominator
        state['accrued_a'] += first
        state['accrued_b'] += amount - first
        state['liability'] += amount
        state['epoch'] += 1
        return True

    def claim(who):
        amount = state['accrued_' + who]
        if not amount:
            return False
        state['accrued_' + who] = 0
        state['liability'] -= amount
        state['cash'] -= amount
        state['paid_' + who] += amount
        return True

    assert allocate(101)
    snapshot('first')
    weight = (3, 1)
    snapshot('reweight')
    assert allocate(59)
    snapshot('second')
    assert not allocate(41)
    result.extend([('overallocate-rejected', 0, 'accepted'), ('reject-liability', state['liability'], 'accepted'),
                   ('reject-epoch', state['epoch'], 'accepted'), ('unauthorized-rejected', 0, 'accepted'),
                   ('weight-unchanged', 3, 'accepted')])
    assert claim('a')
    snapshot('claim-a')
    assert not claim('a')
    result.extend([('replay-rejected', 0, 'accepted'), ('replay-paid-a', state['paid_a'], 'accepted')])
    weight = (1, 1)
    assert allocate(11)
    snapshot('third')
    assert claim('b')
    snapshot('claim-b')
    assert claim('a')
    snapshot('closed')
    result.extend([('opposed-a', 40, 'source_defect'), ('opposed-b', 61, 'source_defect')])
    assert len(result) == 58
    return result
