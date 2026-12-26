"""Independent acceptance reference for the fixed constant-product settlement fixture."""
from fractions import Fraction
from math import ceil


STAGES = ("seed", "entry", "swap_x", "swap_y", "partial_exit", "claim_b")
FIELDS = ("reserve_x", "reserve_y", "custody_x", "custody_y", "shares_a", "shares_b",
          "trader_x", "trader_y", "lp_b_x", "lp_b_y")
FINAL_ENTITLEMENTS = ("pending_a_x", "pending_a_y", "pending_b_x", "pending_b_y")
FROZEN = (
    (800, 800, 0, 0, 800, 0, 300, 150, 400, 400),
    (1200, 1200, 0, 0, 800, 400, 300, 150, 0, 0),
    (1470, 980, 30, 0, 800, 400, 0, 370, 0, 0),
    (1293, 1115, 30, 15, 800, 400, 177, 220, 0, 0),
    (1078, 930, 30, 15, 800, 200, 177, 220, 215, 185),
    (1078, 930, 20, 10, 800, 200, 177, 220, 225, 190),
    (20, 10, 0, 0),
)


def reference():
    reserves = [0, 0]
    fees_a = [0, 0]
    fees_b = [0, 0]
    wallets = [[800, 800], [400, 400], [300, 150]]
    total_assets = tuple(map(sum, zip(*wallets)))
    shares = [0, 0]
    stages = []

    def snapshot():
        custody = [a + b for a, b in zip(fees_a, fees_b, strict=True)]
        for asset, initial in enumerate(total_assets):
            current = reserves[asset] + custody[asset] + sum(wallet[asset] for wallet in wallets)
            if current != initial:
                raise ValueError("reference_token_conservation")
        stages.append((*reserves, *custody, *shares, *wallets[2], *wallets[1]))

    for lp, amount in enumerate((800, 400)):
        old_x, old_y = reserves
        shares[lp] = amount if old_x == 0 else int(Fraction(amount, old_x) * sum(shares))
        if old_x != old_y:
            raise ValueError("reference_unbalanced_entry")
        for asset in range(2):
            reserves[asset] += amount
            wallets[lp][asset] -= amount
        snapshot()

    for asset_in, amount in ((0, 300), (1, 150)):
        asset_out = 1 - asset_in
        fee = int(Fraction(amount, 10))
        net = amount - fee
        invariant = reserves[asset_in] * reserves[asset_out]
        final_in = reserves[asset_in] + net
        # The smallest whole remaining balance that preserves the curve rounds trader output down.
        remaining = ceil(Fraction(invariant, final_in))
        output = reserves[asset_out] - remaining
        fraction_b = Fraction(shares[1], sum(shares))
        fee_b = int(fee * fraction_b)
        fees_b[asset_in] += fee_b
        fees_a[asset_in] += fee - fee_b
        wallets[2][asset_in] -= amount
        wallets[2][asset_out] += output
        reserves[asset_in] = final_in
        reserves[asset_out] = remaining
        snapshot()

    fraction_burn = Fraction(200, sum(shares))
    for asset, reserve in enumerate(reserves):
        returned = int(reserve * fraction_burn)
        wallets[1][asset] += returned
        reserves[asset] -= returned
    shares[1] -= 200
    snapshot()

    for asset, owed in enumerate(fees_b):
        wallets[1][asset] += owed
        fees_b[asset] = 0
    snapshot()
    return (*stages, (*fees_a, *fees_b))


def grade_rows(rows):
    expected = [(stage, field, target) for stage, values in zip(STAGES, FROZEN[:6], strict=True)
                for field, target in zip(FIELDS, values, strict=True)]
    expected.extend(("claim_b", field, target)
                    for field, target in zip(FINAL_ENTITLEMENTS, FROZEN[6], strict=True))
    if type(rows) is not list or len(rows) != len(expected):
        raise ValueError("measurement_count")
    differences = []
    for index, (row, (stage, field, target)) in enumerate(zip(rows, expected, strict=True), 1):
        if (type(row) is not list or len(row) != 5 or row[0] != index
                or any(type(cell) is not int or not 0 <= cell < 2**256 for cell in row)):
            raise ValueError("measurement_shape")
        if row[1] != target:
            differences.append({"row": index, "stage": stage, "field": field,
                                "observed": row[1], "expected": target})
    return differences


def self_check():
    if reference() != FROZEN:
        raise ValueError("frozen_labels_disagree_with_mathematical_reference")
    # These are generated test data for the grader. They are never acceptance evidence.
    rows = [[index, value, 0, 0, 0]
            for index, value in enumerate((value for stage in FROZEN for value in stage), 1)]
    if grade_rows(rows):
        raise ValueError("reference_control_rejected")
    rows[52][1] += 1  # Fee custody X retains one unit owed to B.
    rows[58][1] -= 1  # B receives one unit less. Conservation alone would accept this.
    if [row["row"] for row in grade_rows(rows)] != [53, 59]:
        raise ValueError("wrong_settlement_control_missed")
    for invalid_rows in (rows[:-1], [rows[1], rows[0], *rows[2:]],
                         [[True, *rows[0][1:]], *rows[1:]]):
        try:
            grade_rows(invalid_rows)
        except ValueError:
            continue
        raise ValueError("malformed_control_accepted")
    return {"reference_rows": len(rows), "valid_controls": 1,
            "wrong_settlement_controls_rejected": 1, "malformed_controls_rejected": 3,
            "implementation_runs": 0}


if __name__ == "__main__":
    import json
    print(json.dumps(self_check(), sort_keys=True))
