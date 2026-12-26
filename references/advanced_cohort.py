"""Independent educational fixtures and exact, transactional replay. Not executed."""
from copy import deepcopy

INPUT_BOUND = 10**9
STATE_BOUND = 10**30


class Rejected(ValueError):
    pass


def magnitude(value):
    return {"positive": max(value, 0), "negative": max(-value, 0)}


def number(value, nonnegative=False):
    if type(value) is not int or not -INPUT_BOUND <= value <= INPUT_BOUND:
        raise Rejected("bad_number")
    if nonnegative and value < 0:
        raise Rejected("bad_number")
    return value


def signed(value):
    if type(value) is not dict or set(value) != {"positive", "negative"}:
        raise Rejected("bad_signed")
    p, n = number(value["positive"], True), number(value["negative"], True)
    if p and n:
        raise Rejected("bad_signed")
    return p - n


def pair(value):
    if type(value) is not list or len(value) != 2:
        raise Rejected("bad_dimensions")
    return value


def marks(value):
    try:
        result = [number(x, True) for x in pair(value)]
        if min(result) <= 0:
            raise Rejected("bad_marks")
        return result
    except Rejected:
        raise Rejected("bad_marks") from None


def bounded(value):
    if type(value) is dict:
        for item in value.values():
            bounded(item)
    elif type(value) is list:
        for item in value:
            bounded(item)
    elif type(value) is int and abs(value) > STATE_BOUND:
        raise Rejected("arithmetic_bound")


def read_symbol(report, symbol):
    value = report
    for part in symbol.split("."):
        value = value[int(part)] if type(value) is list else value[part]
    if type(value) is not int or value < 0:
        raise ValueError("symbol is not a nonnegative scalar")
    return value


class Reference:
    """Replay only inputs; never read expected snapshots or expectations."""

    def __init__(self, initial):
        if type(initial) is not dict or set(initial) != {"cash", "insurance", "positions"}:
            raise Rejected("bad_initial")
        cash = [number(x, True) for x in pair(initial["cash"])]
        configured = [[signed(x) for x in pair(row)] for row in pair(initial["positions"])]
        insurance = number(initial["insurance"], True)
        self.s = {"configured_quantities": configured,
                  "accounts": [{"active": 0, "cash": c, "quantity": [0, 0],
                                "entry": [0, 0], "funding_paid": 0, "debt": 0} for c in cash],
                  "insurance": insurance, "keeper_cash": 0,
                  "funding_counterparty_cash": 0, "realized_counterparty_cash": 0,
                  "withdrawn_cash": 0, "initial_total": sum(cash) + insurance}

    def _valuation(self, account, m):
        pnl = [q * (price - entry) for q, price, entry in
               zip(account["quantity"], m, account["entry"])]
        notionals = [abs(q) * price for q, price in zip(account["quantity"], m)]
        equity = account["cash"] + sum(pnl)
        gross = sum(notionals)
        maintenance = (gross + 9) // 10
        return {"instrument_pnl": [magnitude(x) for x in pnl],
                "pnl": magnitude(sum(pnl)), "equity": magnitude(equity),
                "instrument_notional": notionals, "gross": gross,
                "maintenance": maintenance, "healthy": int(equity >= maintenance)}

    def snapshot(self, supplied_marks=None):
        m = marks(supplied_marks) if supplied_marks is not None else None
        s = self.s
        accounts = [{"active": a["active"], "cash": magnitude(a["cash"]),
                     "quantity": [magnitude(q) for q in a["quantity"]],
                     "entry": list(a["entry"]), "funding_paid": magnitude(a["funding_paid"]),
                     "debt": a["debt"]} for a in s["accounts"]]
        state = {"configured_quantities": [[magnitude(q) for q in row]
                                          for row in s["configured_quantities"]],
                 "accounts": accounts, "insurance": s["insurance"],
                 "keeper_cash": s["keeper_cash"],
                 "funding_counterparty_cash": magnitude(s["funding_counterparty_cash"]),
                 "realized_counterparty_cash": magnitude(s["realized_counterparty_cash"]),
                 "withdrawn_cash": s["withdrawn_cash"], "initial_total": s["initial_total"]}
        total = (sum(a["cash"] - a["debt"] for a in s["accounts"])
                 + s["insurance"] + s["keeper_cash"] + s["funding_counterparty_cash"]
                 + s["realized_counterparty_cash"] + s["withdrawn_cash"])
        return {"state": state, "valuation": None if m is None else
                [self._valuation(a, m) for a in s["accounts"]],
                "reconciliation_total": magnitude(total),
                "reconciled": int(total == s["initial_total"])}

    def _execute(self, action):
        shapes = {"initialize": {"kind", "account", "marks"},
                  "fund": {"kind", "rates", "marks"},
                  "withdraw": {"kind", "account", "amount", "marks"},
                  "liquidate": {"kind", "account", "instrument", "marks"}}
        if type(action) is not dict or type(action.get("kind")) is not str:
            raise Rejected("bad_action")
        kind = action["kind"]
        if kind not in shapes or set(action) != shapes[kind]:
            raise Rejected("bad_action")
        m = marks(action["marks"])
        s = self.s
        if kind == "fund":
            rates = [signed(x) for x in pair(action["rates"])]
            for a in s["accounts"]:
                paid = sum(q * r for q, r in zip(a["quantity"], rates))
                a["cash"] -= paid
                a["funding_paid"] += paid
                s["funding_counterparty_cash"] += paid
            return
        index = action["account"]
        if type(index) is not int or index not in (0, 1):
            raise Rejected("bad_account")
        a = s["accounts"][index]
        if kind == "initialize":
            if a["debt"]:
                raise Rejected("residual_debt")
            if a["active"]:
                raise Rejected("already_initialized")
            if a["cash"] <= 0:
                raise Rejected("unfunded")
            a["active"] = 1
            a["quantity"] = list(s["configured_quantities"][index])
            a["entry"] = list(m)
        elif kind == "withdraw":
            amount = number(action["amount"], True)
            if amount == 0:
                raise Rejected("bad_amount")
            if a["cash"] < amount:
                raise Rejected("insufficient_cash")
            pnl = sum(q * (price - entry) for q, price, entry in
                      zip(a["quantity"], m, a["entry"]))
            maintenance = (sum(abs(q) * price for q, price in zip(a["quantity"], m)) + 9) // 10
            if a["cash"] - amount + pnl < maintenance:
                raise Rejected("post_withdrawal_health")
            a["cash"] -= amount
            s["withdrawn_cash"] += amount
        else:
            instrument = action["instrument"]
            if type(instrument) is not int or instrument not in (0, 1):
                raise Rejected("bad_instrument")
            q = a["quantity"][instrument]
            if q == 0:
                raise Rejected("repeated_close")
            if self._valuation(a, m)["healthy"]:
                raise Rejected("healthy_account")
            realized = q * (m[instrument] - a["entry"][instrument])
            cost = (abs(q) * m[instrument] + 99) // 100
            a["cash"] += realized - cost
            s["realized_counterparty_cash"] -= realized
            s["keeper_cash"] += cost
            a["quantity"][instrument] = 0
            if a["cash"] < 0:
                payment = min(s["insurance"], -a["cash"])
                s["insurance"] -= payment
                a["cash"] += payment
                if a["cash"] < 0:
                    a["debt"] += -a["cash"]
                    a["cash"] = 0

    def apply(self, action):
        old = deepcopy(self.s)
        try:
            m = marks(action.get("marks")) if type(action) is dict else None
        except Rejected:
            m = None
        before = self.snapshot(m)
        try:
            self._execute(action)
            bounded(self.s)
            accepted, reason = 1, "ok"
        except Rejected as error:
            self.s = old
            accepted, reason = 0, str(error)
        after = self.snapshot(m)
        return {"input": deepcopy(action), "accepted": accepted, "reason": reason,
                "before": before, "after": after, "state_unchanged": int(self.s == old)}

    def replay(self, actions):
        if type(actions) is not list or len(actions) > 64:
            raise Rejected("bad_action_count")
        return {"actions": [self.apply(row["input"] if type(row) is dict and "input" in row else row)
                            for row in actions]}


# Frozen fixture constructors below do not instantiate or call Reference.
def _initial(cash, insurance, positions):
    return {"cash": cash, "insurance": insurance,
            "positions": [[magnitude(q) for q in row] for row in positions]}


def _a(active, cash, quantity, entry, funding=0, debt=0):
    return {"active": active, "cash": magnitude(cash),
            "quantity": [magnitude(q) for q in quantity], "entry": entry,
            "funding_paid": magnitude(funding), "debt": debt}


def _s(initial, accounts, insurance=None, keeper=0, funding=0, realized=0, withdrawn=0):
    return {"configured_quantities": deepcopy(initial["positions"]), "accounts": accounts,
            "insurance": initial["insurance"] if insurance is None else insurance,
            "keeper_cash": keeper, "funding_counterparty_cash": magnitude(funding),
            "realized_counterparty_cash": magnitude(realized), "withdrawn_cash": withdrawn,
            "initial_total": sum(initial["cash"]) + initial["insurance"]}


def _v(*rows):
    # Rows freeze per-leg PnL, equity, per-leg notional, maintenance, health.
    return [{"instrument_pnl": [magnitude(p0), magnitude(p1)],
             "pnl": magnitude(p0 + p1), "equity": magnitude(equity),
             "instrument_notional": [n0, n1], "gross": n0 + n1,
             "maintenance": maintenance, "healthy": healthy}
            for p0, p1, equity, n0, n1, maintenance, healthy in rows]


def _t(action, before, after, reason="ok"):
    def frozen(item):
        state, valuation = item
        return {"state": deepcopy(state), "valuation": deepcopy(valuation),
                "reconciliation_total": magnitude(state["initial_total"]), "reconciled": 1}
    return {"input": action, "accepted": int(reason == "ok"), "reason": reason,
            "before": frozen(before), "after": frozen(after),
            "state_unchanged": int(before[0] == after[0])}


def _action(kind, supplied_marks, **fields):
    return {"kind": kind, "marks": supplied_marks, **fields}


def _scenario(name, initial, actions, checks):
    expected = []
    for i, row in enumerate(actions):
        for field in ("accepted", "state_unchanged"):
            expected.append({"symbol": f"actions.{i}.{field}", "expected": row[field]})
    expected.extend({"symbol": f"actions.{i}.{path}", "expected": value}
                    for i, path, value in checks)
    if len(expected) > 64 or any(type(x["expected"]) is not int or x["expected"] < 0 for x in expected):
        raise ValueError("fixture expectation budget")
    return {"id": name, "initial": initial, "actions": actions, "expected": expected}


def build_reference():
    i = _initial([100, 60], 50, [[2, -2], [-1, 3]])
    s0 = _s(i, [_a(0, 100, [0, 0], [0, 0]), _a(0, 60, [0, 0], [0, 0])])
    s1 = _s(i, [_a(1, 100, [2, -2], [100, 80]), _a(0, 60, [0, 0], [0, 0])])
    s2 = _s(i, [_a(1, 100, [2, -2], [100, 80]), _a(1, 60, [-1, 3], [100, 80])])
    s3 = _s(i, [_a(1, 90, [2, -2], [100, 80], 10), _a(1, 69, [-1, 3], [100, 80], -9)], funding=1)
    s4 = _s(i, [_a(1, 36, [2, -2], [100, 80], 10), _a(1, 69, [-1, 3], [100, 80], -9)], funding=1, withdrawn=54)
    v0 = _v((0, 0, 100, 0, 0, 0, 1), (0, 0, 60, 0, 0, 0, 1))
    v1 = _v((0, 0, 100, 200, 160, 36, 1), (0, 0, 60, 0, 0, 0, 1))
    v2 = _v((0, 0, 100, 200, 160, 36, 1), (0, 0, 60, 100, 240, 34, 1))
    v2m = _v((20, 20, 140, 220, 140, 36, 1), (-10, -30, 20, 110, 210, 32, 0))
    v3m = _v((20, 20, 130, 220, 140, 36, 1), (-10, -30, 29, 110, 210, 32, 0))
    v3 = _v((0, 0, 90, 200, 160, 36, 1), (0, 0, 69, 100, 240, 34, 1))
    v4 = _v((0, 0, 36, 200, 160, 36, 1), (0, 0, 69, 100, 240, 34, 1))
    v4m = _v((20, 20, 76, 220, 140, 36, 1), (-10, -30, 29, 110, 210, 32, 0))
    actions = [
        _t(_action("initialize", [100, 80], account=0), (s0, v0), (s1, v1)),
        _t(_action("initialize", [100, 80], account=1), (s1, v1), (s2, v2)),
        _t(_action("fund", [110, 70], rates=[magnitude(3), magnitude(-2)]), (s2, v2m), (s3, v3m)),
        _t(_action("withdraw", [100, 80], account=0, amount=55), (s3, v3), (s3, v3), "post_withdrawal_health"),
        _t(_action("withdraw", [100, 80], account=0, amount=54), (s3, v3), (s4, v4)),
        _t(_action("liquidate", [100, 80], account=0, instrument=0), (s4, v4), (s4, v4), "healthy_account"),
        _t(_action("fund", [110, 70], rates=[magnitude(3)]), (s4, v4m), (s4, v4m), "bad_dimensions"),
        _t(_action("fund", [0, 70], rates=[magnitude(3), magnitude(-2)]), (s4, None), (s4, None), "bad_marks"),
        _t(_action("withdraw", [100, 80], account=0, amount=0), (s4, v4), (s4, v4), "bad_amount"),
        _t(_action("withdraw", [100, 80], account=0, amount=37), (s4, v4), (s4, v4), "insufficient_cash")]
    first = _scenario("funding-withdrawal", i, actions, [
        (2, "after.state.accounts.0.cash.positive", 90), (2, "after.state.accounts.1.cash.positive", 69),
        (2, "after.state.accounts.0.funding_paid.positive", 10), (2, "after.state.accounts.1.funding_paid.negative", 9),
        (2, "after.state.funding_counterparty_cash.positive", 1), (2, "before.valuation.0.equity.positive", 140),
        (2, "after.valuation.0.instrument_pnl.0.positive", 20), (2, "after.valuation.0.instrument_pnl.1.positive", 20),
        (2, "after.valuation.0.equity.positive", 130), (2, "after.valuation.1.equity.positive", 29),
        (2, "after.valuation.1.pnl.negative", 40), (2, "after.valuation.0.gross", 360),
        (2, "after.valuation.1.gross", 320), (2, "after.valuation.0.maintenance", 36),
        (2, "after.valuation.1.maintenance", 32), (2, "after.valuation.1.healthy", 0),
        (4, "after.state.accounts.0.cash.positive", 36), (4, "after.state.withdrawn_cash", 54),
        (4, "after.valuation.0.equity.positive", 36), (4, "after.valuation.0.maintenance", 36),
        (4, "after.valuation.0.healthy", 1), (4, "after.reconciliation_total.positive", 210)])

    i = _initial([20, 80], 7, [[3, -1], [-2, 1]])
    s0 = _s(i, [_a(0, 20, [0, 0], [0, 0]), _a(0, 80, [0, 0], [0, 0])])
    s1 = _s(i, [_a(1, 20, [3, -1], [100, 100]), _a(0, 80, [0, 0], [0, 0])])
    s2 = _s(i, [_a(1, 20, [3, -1], [100, 100]), _a(1, 80, [-2, 1], [100, 100])])
    s3 = _s(i, [_a(1, 0, [0, -1], [100, 100], debt=125), _a(1, 80, [-2, 1], [100, 100])], insurance=0, keeper=2, realized=150)
    s4 = _s(i, [_a(1, 0, [0, 0], [100, 100], debt=157), _a(1, 80, [-2, 1], [100, 100])], insurance=0, keeper=4, realized=180)
    v0 = _v((0, 0, 20, 0, 0, 0, 1), (0, 0, 80, 0, 0, 0, 1))
    v1 = _v((0, 0, 20, 300, 100, 40, 0), (0, 0, 80, 0, 0, 0, 1))
    v2 = _v((0, 0, 20, 300, 100, 40, 0), (0, 0, 80, 200, 100, 30, 1))
    v2m = _v((-150, -30, -160, 150, 130, 28, 0), (100, 30, 210, 100, 130, 23, 1))
    v3 = _v((0, -30, -30, 0, 130, 13, 0), (100, 30, 210, 100, 130, 23, 1))
    v4 = _v((0, 0, 0, 0, 0, 0, 1), (100, 30, 210, 100, 130, 23, 1))
    actions = [
        _t(_action("initialize", [100, 100], account=0), (s0, v0), (s1, v1)),
        _t(_action("initialize", [100, 100], account=1), (s1, v1), (s2, v2)),
        _t(_action("liquidate", [50, 130], account=0, instrument=0), (s2, v2m), (s3, v3)),
        _t(_action("liquidate", [50, 130], account=0, instrument=0), (s3, v3), (s3, v3), "repeated_close"),
        _t(_action("initialize", [50, 130], account=0), (s3, v3), (s3, v3), "residual_debt"),
        _t(_action("liquidate", [50, 130], account=0, instrument=1), (s3, v3), (s4, v4)),
        _t(_action("liquidate", [50, 130], account=1, instrument=1), (s4, v4), (s4, v4), "healthy_account"),
        _t(_action("withdraw", [50, 130], account=0, amount=1), (s4, v4), (s4, v4), "insufficient_cash")]
    second = _scenario("partial-insurance", i, actions, [
        (2, "before.valuation.0.pnl.negative", 180), (2, "before.valuation.0.equity.negative", 160),
        (2, "before.valuation.0.maintenance", 28), (2, "after.state.accounts.0.cash.positive", 0),
        (2, "after.state.accounts.0.debt", 125), (2, "after.state.insurance", 0),
        (2, "after.state.keeper_cash", 2), (2, "after.state.realized_counterparty_cash.positive", 150),
        (2, "after.state.accounts.0.quantity.0.positive", 0), (2, "after.state.accounts.0.quantity.1.negative", 1),
        (2, "after.state.accounts.0.entry.1", 100), (2, "after.valuation.0.pnl.negative", 30),
        (2, "after.valuation.0.equity.negative", 30), (2, "after.valuation.0.maintenance", 13),
        (2, "after.valuation.0.healthy", 0), (2, "after.valuation.1.equity.positive", 210),
        (5, "after.state.accounts.0.debt", 157), (5, "after.state.keeper_cash", 4),
        (5, "after.state.realized_counterparty_cash.positive", 180), (5, "after.valuation.0.healthy", 1),
        (5, "after.reconciliation_total.positive", 107)])

    i = _initial([15, 0], 10, [[1, -2], [1, 1]])
    s0 = _s(i, [_a(0, 15, [0, 0], [0, 0]), _a(0, 0, [0, 0], [0, 0])])
    s1 = _s(i, [_a(1, 15, [1, -2], [100, 100]), _a(0, 0, [0, 0], [0, 0])])
    s2 = _s(i, [_a(1, 43, [0, -2], [100, 100]), _a(0, 0, [0, 0], [0, 0])], keeper=2, realized=-30)
    s3 = _s(i, [_a(1, 0, [0, 0], [100, 100], debt=10), _a(0, 0, [0, 0], [0, 0])], insurance=0, keeper=5, realized=30)
    v0 = _v((0, 0, 15, 0, 0, 0, 1), (0, 0, 0, 0, 0, 0, 1))
    v1 = _v((0, 0, 15, 100, 200, 30, 0), (0, 0, 0, 0, 0, 0, 1))
    v1m = _v((30, -60, -15, 130, 260, 39, 0), (0, 0, 0, 0, 0, 0, 1))
    v2 = _v((0, -60, -17, 0, 260, 26, 0), (0, 0, 0, 0, 0, 0, 1))
    v3 = _v((0, 0, 0, 0, 0, 0, 1), (0, 0, 0, 0, 0, 0, 1))
    actions = [
        _t(_action("initialize", [100, 100], account=0), (s0, v0), (s1, v1)),
        _t(_action("initialize", [100, 100], account=1), (s1, v1), (s1, v1), "unfunded"),
        _t(_action("liquidate", [130, 130], account=0, instrument=0), (s1, v1m), (s2, v2)),
        _t(_action("withdraw", [130, 130], account=0, amount=1), (s2, v2), (s2, v2), "post_withdrawal_health"),
        _t(_action("liquidate", [130, 130], account=0, instrument=1), (s2, v2), (s3, v3)),
        _t(_action("liquidate", [130, 130], account=0, instrument=1), (s3, v3), (s3, v3), "repeated_close"),
        _t(_action("initialize", [130, 130], account=0), (s3, v3), (s3, v3), "residual_debt")]
    third = _scenario("positive-realization", i, actions, [
        (1, "after.state.accounts.1.active", 0), (2, "before.valuation.0.instrument_pnl.0.positive", 30),
        (2, "before.valuation.0.instrument_pnl.1.negative", 60), (2, "before.valuation.0.equity.negative", 15),
        (2, "before.valuation.0.maintenance", 39), (2, "after.state.accounts.0.cash.positive", 43),
        (2, "after.state.keeper_cash", 2), (2, "after.state.realized_counterparty_cash.negative", 30),
        (2, "after.state.insurance", 10), (2, "after.state.accounts.0.debt", 0),
        (2, "after.valuation.0.pnl.negative", 60), (2, "after.valuation.0.equity.negative", 17),
        (2, "after.valuation.0.maintenance", 26), (2, "after.valuation.0.healthy", 0),
        (4, "after.state.accounts.0.cash.positive", 0), (4, "after.state.accounts.0.debt", 10),
        (4, "after.state.insurance", 0), (4, "after.state.keeper_cash", 5),
        (4, "after.state.realized_counterparty_cash.positive", 30), (4, "after.reconciliation_total.positive", 25)])
    return deepcopy({"schema": 1, "scenarios": [first, second, third], "limitations": [
        "Proposed static fixtures and replay; no execution or runtime observations supplied.",
        "Local withdrawn_cash amends the policy conservation identity after withdrawals.",
        "Exactly two accounts/instruments; input magnitudes <=10^9; stored scalar magnitudes <=10^30.",
        "Python exact integers; replay batches contain at most 64 actions.",
        "Zero cash is unfunded; no initial-margin opening gate is imposed.",
        "Closed entries are retained; debt accumulates; debt does not alter the stated equity formula.",
        "No assurance of execution liquidity, authentic prices, general margin adequacy or flash resistance."]})
