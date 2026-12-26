"""Exact allocation model for an explicitly funded local shared insurance pool."""
from collections.abc import Mapping
from dataclasses import dataclass
import re

PARTICIPANT = re.compile(r"[a-z][a-z0-9-]{0,31}")
MAX_QUANTITY = 2**64 - 1


@dataclass(frozen=True)
class Settlement:
    payments: dict[str, int]
    debts: dict[str, int]
    insurance: int


def settle(debt: Mapping[str,int], losses: Mapping[str,int], insurance: int, funding: int) -> Settlement:
    """One epoch with integer units, per-beneficiary claims and stable-ID tie breaking."""
    if not 1 <= len(debt) <= 64 or debt.keys() != losses.keys():
        raise ValueError("fixed participant set required")
    if any(not isinstance(ident,str) or not PARTICIPANT.fullmatch(ident) for ident in debt):
        raise ValueError("normalized participant IDs required")
    if any(type(amount) is not int or not 0 <= amount <= MAX_QUANTITY
           for amount in (*debt.values(), *losses.values(), insurance, funding)):
        raise ValueError("amount outside integer unit domain")
    claims = {ident: debt[ident] + losses[ident] for ident in sorted(debt)}
    available = insurance + funding
    if max(claims.values()) > MAX_QUANTITY or available > MAX_QUANTITY:
        raise ValueError("combined balance outside integer unit domain")
    liability = sum(claims.values())
    spent = min(available, liability)
    payments = dict.fromkeys(claims, 0)
    if spent:
        quotients = {ident: divmod(amount * spent, liability) for ident, amount in claims.items()}
        payments = {ident: quotient for ident, (quotient, _) in quotients.items()}
        priority = sorted(claims, key=lambda ident: (-quotients[ident][1], ident))
        for ident in priority[:spent - sum(payments.values())]:
            payments[ident] += 1
    return Settlement(payments, {ident: claims[ident] - payments[ident] for ident in claims}, available - spent)
