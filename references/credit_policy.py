"""Exact financial policy for two authorized synthetic positions and an explicit quote clock."""
from dataclasses import dataclass, field
from fractions import Fraction


@dataclass
class CreditBook:
    tick: int = 0
    price: int = 5
    observed: int = 0
    reserve: int = 250
    collateral: list[int] = field(default_factory=lambda: [0,0])
    principal: list[int] = field(default_factory=lambda: [0,0])
    receipts: list[int] = field(default_factory=lambda: [0,0])
    borrowed: int = 0
    repaid: int = 0

    def snapshot(self):
        debt = sum(self.principal)
        limits = [int(Fraction(quantity * self.price * 3, 5)) for quantity in self.collateral]
        return [self.tick,self.price,self.observed,self.reserve,*self.collateral,*self.principal,
                self.borrowed,self.repaid,*self.receipts,debt,debt+self.reserve,*limits]

    def apply(self, who, op, amount, aux):
        if not 0 < amount <= 1_000_000:
            return False
        if who == 2:
            if op == 4 and aux == 1 and amount <= 100:
                self.price, self.observed = amount,self.tick
                return True
            if op == 5 and not aux and amount > self.tick:
                self.tick = amount
                return True
            return False
        if who not in (0,1) or aux != 0:
            return False
        quantity, debt = self.collateral[who], self.principal[who]
        fresh = self.tick - self.observed <= 3
        if op == 0 and quantity+amount <= 1_000_000:
            self.collateral[who] += amount
        elif op == 1 and amount <= quantity and (debt == 0 or fresh and debt <= Fraction((quantity-amount)*self.price*3,5)):
            self.collateral[who] -= amount
        elif op == 2 and fresh and amount <= self.reserve and debt+amount <= Fraction(quantity*self.price*3,5):
            self.principal[who] += amount
            self.borrowed += amount
            self.reserve -= amount
            self.receipts[who] += 1
        elif op == 3 and amount <= debt:
            self.principal[who] -= amount
            self.repaid += amount
            self.reserve += amount
        else:
            return False
        return True
