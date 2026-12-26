"""Grade a reusable exact insurance policy against separate rational and authored labels."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"references"))
from shared_insurance import settle

LABELS = ROOT/"tests/labels/shared-insurance-epochs.json"


def fractions(claims, available):
    total = sum(claims.values())
    if not total:
        return dict.fromkeys(claims,0)
    paid = min(available,total)
    ideals = {key: Fraction(paid * value,total) for key,value in claims.items()}
    rounded = {key: int(exact) for key,exact in ideals.items()}
    winners = sorted(ideals,key=lambda key: (rounded[key]-ideals[key],key))[:paid-sum(rounded.values())]
    return {key:rounded[key]+(key in winners) for key in ideals}


def run():
    raw = LABELS.read_bytes()
    policy = json.loads(raw)
    ids = policy["participants"]
    debts = dict.fromkeys(ids,0)
    insurance = 0
    checks = 0
    for epoch in policy["epochs"]:
        result = settle(debts,epoch["losses"],insurance,epoch["funding"])
        if (result.payments,result.debts,result.insurance) != (epoch["payments"],epoch["debts"],epoch["insurance"]):
            raise ValueError("independent temporal labels disagree")
        debts,insurance = result.debts,result.insurance
        checks += 2*len(ids)+1
    dynamic = 0
    for a,b,c,capital in product(range(5),range(5),range(5),range(13)):
        claims = dict(zip(ids,(a,b,c),strict=True))
        result = settle(dict.fromkeys(ids,0),claims,0,capital)
        if (result.payments != fractions(claims,capital)
                or sum(result.payments.values()) + result.insurance != capital
                or any(result.payments[key]+result.debts[key] != claims[key] for key in ids)):
            raise ValueError("independent bounded economic reference disagreement")
        dynamic += 1
    return {"schema":1,"evidence_kind":"abstract_mathematical_model","sequence_epochs":len(policy["epochs"]),
            "independent_scalar_labels":checks,"rational_grid_cases":dynamic,"implementation_credit":False,
            "labels_sha256":sha256(raw).hexdigest(),
            "policy":"shared capital, pay proportional floor shares, award residues by exact fractional order and stable ID"}


if __name__ == "__main__":
    print(json.dumps(run(),sort_keys=True))
