"""Bounded reference specifications for isolated synthetic financial models."""
from fractions import Fraction
import hashlib
import hmac
import json


def authorize(item):
    return (item["role"] in item["allowed_roles"] and item["initialized"]
            and item["call_depth"] <= item["maximum_depth"] and item["dependency_ok"])


def token(item):
    debited = item["before"] - item["after"]
    return (item["return_kind"] in item["accepted_returns"] and 0 <= debited <= item["allowance"]
            and debited == item["received"] + item["fee"])


def message_binding(item):
    # This is a local keyed-authenticator fixture, with no public-key or chain semantics.
    key = b"public synthetic calibration key"
    payload = json.dumps(item["statement"], sort_keys=True, separators=(",", ":")).encode("ascii")
    calculated = hmac.new(key, payload, hashlib.sha256).hexdigest()
    return (hmac.compare_digest(calculated, item["tag"]) and item["statement"]["domain"] == item["domain"]
            and item["statement"]["nonce"] == item["nonce"] and item["now"] <= item["statement"]["until"])


def rounded(item):
    result = Fraction(item["units"] * item["multiplier"], item["divisor"])
    return result.numerator // result.denominator == item["observed"]


def credit(item):
    required = Fraction(item["debt"] * item["margin_bps"], 10_000)
    return (item["collateral"] >= required and item["debt"] <= item["cap"]
            and item["liquid_reserves"] >= item["withdrawal"])


def weighted(item):
    x, y = item["before"]
    next_x, next_y = item["after"]
    return min(x, y, next_x, next_y) > 0 and next_x**2 * next_y >= x**2 * y


def curve_root(item):
    # Monotone toy curve y*y + k*y on a bounded integer interval. This is not a pool implementation.
    lo, hi, k, target = 0, item["max"], item["k"], item["target"]
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid * (mid + k) <= target:
            lo = mid
        else:
            hi = mid - 1
    return lo == item["observed"] and lo < item["max"]


def oracle(item):
    if not item["sequencer_ready"]:
        return False
    for feed in item["feeds"]:
        age = item["now"] - feed["timestamp"]
        if feed["available"] and feed["price"] > 0 and 0 <= age <= item["max_age"]:
            value = Fraction(feed["price"] * item["amount"], 10**feed["decimals"])
            return value == Fraction(item["expected_num"], item["expected_den"])
    return False


def stress(item):
    assets = sum(Fraction(position["assets"] * position["remaining_bps"], 10_000)
                 for position in item["positions"])
    liquid = sum(pos["liquid"] for pos in item["positions"])
    return assets >= item["liabilities"] and liquid >= item["withdrawals"]


def backing(item):
    supply = item["supply"] + item["mint"] - item["redeem"]
    reserves = item["reserves"] + item["deposit"] - item["payout"]
    return supply >= 0 and reserves >= 0 and reserves * 10_000 >= supply * item["minimum_bps"]


def margin(item):
    value = sum(pos["collateral"] + pos["pnl"] - pos["funding"] for pos in item["positions"])
    floor = sum(Fraction(abs(pos["exposure"]) * pos["margin_bps"], 10_000) for pos in item["positions"])
    return value + item["insurance_allocated"] >= floor


def reward(item):
    return (item["old_checkpoint"] <= item["new_checkpoint"] <= item["epoch_end"]
            and min(item["paid"], item["unclaimed"], item["unallocated"]) >= 0
            and item["funded"] == item["paid"] + item["unclaimed"] + item["unallocated"])


def governance(item):
    return (item["approved_votes"] >= item["quorum"] and item["now"] >= item["approved_at"] + item["delay"]
            and item["executor"] == item["authorized_executor"] and not item["executed"])


def composition(item):
    left, right = item["before"]
    next_left, next_right = item["after"]
    if not item["committed"]:
        return (left, right) == (next_left, next_right)
    return min(next_left, next_right) >= 0 and left + right == next_left + next_right


def bridge(item):
    escrow, supply, sequence = item["escrow"], item["supply"], item["sequence"]
    outcomes = []
    for message in item["messages"]:
        accepted = (message["verified"] and message["finalized"] and message["asset"] == item["asset"]
                    and message["domain"] == item["domain"] and message["sequence"] == sequence + 1
                    and message["amount"] > 0 and supply + message["amount"] <= escrow)
        if accepted:
            sequence += 1
            supply += message["amount"]
        outcomes.append(accepted)
    return outcomes == item["observed_acceptance"] and supply == item["observed_supply"]


def native(item):
    before_a, before_b = item["before"]
    after_a, after_b = item["observed"]
    amount = item["amount"]
    if item["commit"] and 0 <= amount <= before_a and before_b + amount <= 2**64 - 1:
        return (after_a, after_b) == (before_a - amount, before_b + amount)
    return (after_a, after_b) == (before_a, before_b)


def public_input(item):
    # Commitment binding only. This fixture does not verify a proof or a circuit.
    packed = json.dumps([item["domain"], item["public_inputs"]], separators=(",", ":")).encode("ascii")
    return hmac.compare_digest(hashlib.sha256(packed).hexdigest(), item["commitment"])


def settlement(item):
    balance = item["initial"]
    pending = []
    paid = []
    available = True
    for event in item["events"]:
        kind = event[1]
        if kind == "fund":
            balance += event[2]
        elif kind == "withdraw":
            pending.append(event[2])
        elif kind == "outage":
            available = False
        elif kind == "recover":
            available = True
        if available:
            while pending and pending[0] <= balance:
                amount = pending.pop(0)
                balance -= amount
                paid.append((event[0], amount))
    return {"balance": balance, "pending": pending, "paid": [list(row) for row in paid]}


RULES = {
    "authorize": authorize, "token": token, "message_binding": message_binding,
    "rounded": rounded, "credit": credit, "weighted": weighted, "curve_root": curve_root,
    "oracle": oracle, "stress": stress, "backing": backing, "margin": margin,
    "reward": reward, "governance": governance, "composition": composition,
    "bridge": bridge, "native": native, "public_input": public_input,
    "settlement": lambda item: settlement(item) == item["observed"],
}


def verify(catalog, enabled):
    results = []
    for spec in catalog["specifications"]:
        if spec["module"] not in enabled or spec["rule"] not in RULES:
            continue
        method = RULES[spec["rule"]]
        corrected = method(spec["corrected"])
        incorrect = method(spec["incorrect"])
        results.append({"property": spec["id"], "module": spec["module"], "method": "exact_reference",
                        "corrected": corrected, "incorrect": incorrect,
                        "expected": corrected is True and incorrect is False})
    return results
