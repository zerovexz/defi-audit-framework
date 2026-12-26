"""Exact approvals and balances for the educational reserve settlement."""
from fractions import Fraction


class Reference:
    def __init__(self):
        self.state = [12, 8, 0, 0, 120, 40, 60, 26, 12, 0, 0, 0, 18, 2, 200, 0]

    def apply(self, who, op, amount, paid):
        if not (0 < amount <= 1000 and 0 <= paid <= 1000):
            return False
        old = self.state
        new = list(old)
        floor = 110
        is_user = who in (0, 1)
        is_operator = who == 2
        if paid and op != 6:
            return False
        if op == 0 and is_user and amount <= old[who] and amount <= old[4] - floor:
            new[who] -= amount
            new[2 + who] += amount
            new[4] -= amount
        elif op == 1 and is_user and old[5 + who]:
            debt = old[5 + who]
            pledged = old[7 + who]
            if amount != pledged * old[13] or Fraction(amount, debt) >= Fraction(3, 2) or amount > old[14]:
                return False
            recover = min(amount, debt)
            short = debt - recover
            covered = min(short, old[12])
            new[4] += recover + covered
            new[5 + who] = 0
            new[7 + who] = 0
            new[9 + who] += amount - recover
            new[11] += short - covered
            new[12] -= covered
            new[14] -= amount
            new[15] += pledged
        elif op == 2 and is_operator and old[4] - amount >= floor + sum(old[:2]):
            new[4] -= amount
            new[14] += amount
        elif op == 3 and is_user and amount <= old[9 + who]:
            new[9 + who] -= amount
            new[2 + who] += amount
        elif op == 4 and is_operator and amount <= 10:
            new[13] = amount
        elif op == 5 and is_operator and amount <= old[14]:
            new[12] += amount
            new[14] -= amount
        elif op == 6 and is_operator and old[4] - amount >= floor and amount < paid <= old[14] + amount:
            new[4] += paid - amount
            new[14] += amount - paid
        else:
            return False
        assert sum(new[i] for i in (2, 3, 4, 9, 10, 12, 14)) == 338
        assert new[7] + new[8] + new[15] == 38
        assert new[4] >= floor and min(new) >= 0
        self.state = new
        return True
