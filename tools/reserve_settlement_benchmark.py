"""Freeze, prepare and grade the closed reserve settlement benchmark."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / subdir) for subdir in ("references", "src", "tools")]
from reserve_settlement import Reference
from foundation import Blocked
import integrated_assessment as integrated
import package_preparation as preparation
from product_acceptance import put

BASE = "research/reserve-settlement"
LABELS = "tests/labels/reserve-settlement.json"
STATE = "specifications/coverage/reserve-settlement-state.json"
INTERFACE = "specifications/interfaces/reserve-settlement.json"
FIXTURE = "fixtures/reserve-settlement/Settlement.sol"
PORTFOLIO = "evaluation/reserve-settlement-portfolio.json"
CASES = (
    "custody-direct", "custody-gross", "redemption-debit", "residual-report",
    "redemption-repair", "residual-repair",
)
MAP = {
    "liability": ("collateral-transition-health", ("first-debt", "second-debt", "collateral-delivery")),
    "surplus": ("composition-accounting", ("first-surplus", "claimed-surplus")),
    "redemption": ("redemption-eligibility", ("first-redeemed", "second-redeemed", "first-shares")),
    "reserve": ("composition-accounting", ("withdrawal-floor", "closing-reserve")),
    "residual": ("composition-accounting", ("insurance-used", "residual-debt")),
    "facility": ("temporary-liquidity-close", ("paid-fee", "rejected-payment-reserve")),
    "custody": ("composition-accounting", ("first-cash-total", "second-cash-total", "facility-cash-total")),
}
EXTRA_CASES = {"missing-liability-feed": "incomplete", "market-price-truth": "unsupported"}
UNITS = "cash-unit"
FIELDS = [
    "shares-first", "shares-second", "cash-first", "cash-second", "reserve",
    "debt-first", "debt-second", "pledged-first", "pledged-second", "surplus-first",
    "surplus-second", "bad-debt", "insurance", "quote", "cash-buyer", "collateral-buyer",
]
MEASURE = (
    (2, 5, "first-debt"), (2, 9, "first-surplus"),
    (3, 0, "first-shares"), (3, 2, "first-redeemed"), (3, None, "first-cash-total"),
    (5, 4, "withdrawal-floor"),
    (8, 6, "second-debt"), (8, 11, "residual-debt"), (8, 12, "insurance-used"),
    (8, 15, "collateral-delivery"), (8, None, "second-cash-total"),
    (9, 2, "claimed-surplus"), (10, 3, "second-redeemed"),
    (13, 4, "paid-fee"), (13, None, "facility-cash-total"),
    (14, 4, "rejected-payment-reserve"), (16, 4, "closing-reserve"),
)
CASH_SLOTS = (2, 3, 4, 9, 10, 12, 14)
RECORDER = """// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {Settlement} from "./Settlement.sol";

contract Recorder {
    event Observation(uint256 row, uint256 value, uint256 a, uint256 b, uint256 c);
    event Frame(uint256 step, bool afterCall, uint256[16] state);
    event Call(uint256 step, uint256 who, uint256 operation, uint256 amount, uint256 paid, bool success, bytes result);
    uint256 private row;

    function observe(Settlement book, uint256 index, uint256 who, uint256 kind, uint256 amount, uint256 paid) private {
        emit Frame(index, false, book.snapshot());
        (bool success, bytes memory returned) = address(book).call(abi.encodeCall(book.act, (who, kind, amount, paid)));
        emit Call(index, who, kind, amount, paid, success, returned);
        uint256[16] memory state = book.snapshot();
        emit Frame(index, true, state);
__MEASURE__
    }

    function test_RecordObservations() external {
        Settlement book = new Settlement();
        emit Frame(0, false, book.snapshot());
__CALLS__
    }
}
"""


def digest(data):
    return sha256(data).hexdigest()


def binding(path):
    return {"path": path, "sha256": digest((ROOT / path).read_bytes())}


def store(path, body):
    put(ROOT / path, body if isinstance(body, bytes) else preparation.encoded(body))
    return binding(path)


def reference(labels):
    model = Reference()
    initial = model.state
    actions = []
    for index, row in enumerate(labels["operations"], 1):
        before = model.state
        accepted = model.apply(*row["call"])
        if accepted is not row["accepted"]:
            raise Blocked(f"hand-calculated accept label disagreement at step {index}")
        for field, expectation in row.get("values", {}).items():
            if model.state[FIELDS.index(field)] != expectation:
                raise Blocked(f"hand-calculated {field} label disagreement at step {index}")
        actions.append({"id": index, "arguments": row["call"], "accepted": accepted,
                        "before": before, "after": model.state})
    return {"schema": 1, "initial": initial, "actions": actions}


def replace_exact(source, old, new):
    if source.count(old) != 1:
        raise Blocked("educational_fixture_change_not_unique")
    return source.replace(old, new)


def fixture(name, source):
    if name in {"custody-gross", "residual-report", "residual-repair"}:
        source = replace_exact(source, """        cash.move(BUYER, POOL, collected);
        cash.move(BUYER, SURPLUS + who, proceeds - collected);""", """        cash.move(BUYER, POOL, proceeds);
        cash.move(POOL, SURPLUS + who, proceeds - collected);""")
    if name == "redemption-debit":
        source = replace_exact(source, "cash.move(POOL, WALLET + who, amount);",
                               "cash.move(POOL, WALLET + who, amount - 1);")
    if name == "redemption-repair":
        source = replace_exact(source, "cash.move(POOL, WALLET + who, amount);",
                               "cash.move(POOL, WALLET + who, units - shares[who]);")
    if name == "residual-report":
        source = replace_exact(source, "shortfall += gap - funded;", "shortfall += gap > funded ? gap - funded - 1 : 0;")
    if name == "residual-repair":
        source = replace_exact(source, "shortfall += gap - funded;", "shortfall += obligation - collected - funded;")
    return source.encode()


def frozen_inputs():
    label = binding(LABELS)
    labels = json.loads((ROOT / LABELS).read_bytes())
    value = reference(labels)
    actions = value["actions"]
    scripts, observations, rules = [], {}, []
    parameters = {}
    requirements = {check: req for req, checks in MAP.values() for check in checks}
    for number, (step, offset, check) in enumerate(MEASURE, 1):
        slots = CASH_SLOTS if offset is None else (offset,)
        observed = " + ".join(f"state[{slot}]" for slot in slots)
        scripts.append(f"        if (index == {step}) emit Observation(++row, {observed}, 0, 0, 0);")
        target = sum(actions[step - 1]["after"][slot] for slot in slots)
        unit = "claim-unit" if offset == 0 else "collateral-unit" if offset == 15 else UNITS
        observations[check] = {"origin":"independent_reference", "property":f"SETTLE-{number}", "unit":unit}
        rules.append({"id":check,"requirement":requirements[check],"purpose":"assessment",
                      "assumptions":"Project-owned custody ledgers with synthetic prices and fixed participant roles.",
                      "limit":"Only the named operation or conserved aggregate in the frozen local trace.",
                      "when":None,"assert":{"left":{"fact":check},"relation":"equal",
                                           "right":{"unit":unit,"value":target}}})
        parameters[check] = {"state_after_action":step, "slots":list(slots), "requirement":requirements[check]}
    interface = {"schema":1,"description":"Educational reserve settlement with raw local asset observations.",
                 "route":"solidity","provenance":f"Exact rational model and hand-calculated controls {label['sha256']}.",
                 "recording_order":list(observations),"measurements":observations,"checks":rules}
    calls = ["        observe(book, " + ", ".join(map(str, (row["id"], *row["arguments"]))) + ");" for row in actions]
    recorder = RECORDER.replace("__MEASURE__","\n".join(scripts)).replace("__CALLS__","\n".join(calls)).encode()
    return label, value, interface, parameters, recorder


def freeze():
    label, value, interface, parameters, observer = frozen_inputs()
    state = store(STATE, value)
    interface_pin = store(INTERFACE, interface)
    source = (ROOT / FIXTURE).read_text(encoding="utf-8")
    packages = {}
    for case in CASES:
        package = f"settle-{case}"
        directory = f"assessments/{package}"
        files = [store(f"{directory}/contracts/Settlement.sol", fixture(case, source)),
                 store(f"{directory}/contracts/Recorder.sol", observer)]
        recipe = {"schema":1, "name":package,"project":package,"alias":"package","route":"solidity",
                  "description":"Approved local educational reserve settlement.",
                  "profile":"recorded-relations","source":directory,"source_root":"contracts",
                  "files":{"sources":["contracts/Settlement.sol"],"tests":["contracts/Recorder.sol"],"documentation":[]},
                  "settings":preparation.SETTINGS["solidity"], "interface":interface_pin,
                  "unassessed":["Market accuracy, external token behavior and real custody are unassessed."]}
        entry = store(f"specifications/preparations/{package}.json", recipe)
        packages[case] = {"source_files":files, "recipe":entry}
    portfolio = {"schema":1,"labels":label,"state":state,"interface":interface_pin,
                 "reference":binding("references/reserve_settlement.py"),
                 "fixture":binding(FIXTURE),"assessment":packages,"scenario_checks":parameters,
                 "scoring":{"roles":MAP,"weak_subsuite":list(MAP["custody"][1]),
                    "runtime_rule":"A complete pinned replay is mandatory. A mismatch in full-state evidence is a defect.",
                    "missing-liability-feed":{"role":"liability","missing":"independent-liability-feed"},
                    "market-price-truth":{"outside_scope":"External price truth is outside approved local observations."},
                    "repair_pairs":{"redemption-debit":"redemption-repair","residual-report":"residual-repair"}},
                 "network":False}
    return store(PORTFOLIO, portfolio)


def approved(pin):
    if binding(PORTFOLIO)["sha256"] != pin:
        raise Blocked("reserve_settlement_portfolio_changed")
    portfolio = json.loads((ROOT / PORTFOLIO).read_bytes())
    for item in [portfolio["labels"], portfolio["state"], portfolio["interface"], portfolio["reference"], portfolio["fixture"]]:
        if binding(item["path"]) != item:
            raise Blocked("reserve_settlement_input_changed")
    return portfolio


def prepare(pin, case, execute):
    portfolio = approved(pin)
    spec = portfolio["assessment"][case]
    for item in [spec["recipe"], *spec["source_files"]]:
        if binding(item["path"]) != item:
            raise Blocked("reserve_settlement_source_changed")
    recipe = spec["recipe"]
    args = (ROOT, recipe["path"], recipe["sha256"])
    state = portfolio["state"]
    draft = preparation.preview(*args)[0]
    preparation.prepare(*args, write=True, preview_pin=draft["preparation_sha256"])
    preview = integrated.preview(*args, state["path"], state["sha256"])
    approval = preview["approval_sha256"]
    if not execute:
        return {"case":case,"approval":approval}
    result = integrated.execute(*args, approval, state["path"], state["sha256"])
    grades = result["full_state_grades"]
    if len(grades) != 1:
        raise Blocked("reserve_settlement_incomplete_grade")
    observed = grades[0]
    if observed["status"] not in {"matched","source_discrepancy"}:
        raise Blocked(f"reserve_settlement_replay_incomplete: {observed.get('reason')}")
    raw = result["workflow"]["analysis"]["checks"]
    rows = {row["id"]:row["status"] for row in raw}
    return {"case":case,"approval":approval,"assessment":binding(f"runs/integrated-assessments/{approval}/result.json"),
            "exports":result["exports"],"complete_status":observed["status"],
            "actions":observed["actions"],"snapshots":observed["snapshots"],
            "comparisons":observed["state_field_comparisons"],"checks":rows,
            "first_difference":observed["differences"][0] if observed["differences"] else None}


def provide_labels():
    ops = [
        ([2,2,1,0],False,{"reserve":120}),
        ([0,1,52,0],True,{"reserve":160,"debt-first":0,"surplus-first":12,"cash-buyer":148,"collateral-buyer":26}),
        ([0,0,7,0],True,{"cash-first":7,"shares-first":5,"reserve":153}),
        ([2,2,31,0],False,{"reserve":153}),
        ([2,2,30,0],True,{"reserve":123,"cash-buyer":178}),
        ([2,4,3,0],True,{"quote":3}),
        ([1,1,35,0],False,{"debt-second":60}),
        ([1,1,36,0],True,{"reserve":177,"debt-second":0,"insurance":0,"bad-debt":6,"collateral-buyer":38}),
        ([0,3,12,0],True,{"cash-first":19,"surplus-first":0}),
        ([1,0,8,0],True,{"cash-second":8,"shares-second":0,"reserve":169}),
        ([1,3,1,0],False,{"cash-second":8}),
        ([2,5,6,0],True,{"insurance":6,"cash-buyer":136}),
        ([2,6,9,10],True,{"reserve":170,"cash-buyer":135}),
        ([2,6,9,9],False,{"reserve":170,"cash-buyer":135}),
        ([2,2,55,0],True,{"reserve":115,"cash-buyer":190}),
        ([0,0,5,0],True,{"reserve":110,"cash-first":24,"shares-first":0}),
        ([0,1,1,0],False,{"debt-first":0}),
        ([0,4,5,0],False,{"quote":3}),
    ]
    defects = {"redemption-debit":"defect", "residual-report":"defect"}
    expected = {case:defects.get(case,"clean") for case in CASES}
    return {"schema":1,
            "basis":"Manual cash and collateral journal, checked against a separately implemented exact ratio model before runtime. Same author, no third-party blind review.",
            "operations":[{"call":call,"accepted":yes,"values":values} for call,yes,values in ops],
            "source_cases":{**expected,**EXTRA_CASES},
            "first_discrepancies":{"redemption-debit":{"step":3,"field":"after"},
                                   "residual-report":{"step":8,"field":"after"}}}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "prepare", "run"))
    parser.add_argument("--pin")
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    if args.action == "freeze":
        store(LABELS, provide_labels())
        result = freeze()
    else:
        if not args.pin or not args.case:
            parser.error("--pin and --case are required")
        result = prepare(args.pin, args.case, args.action == "run")
        if args.action == "run":
            store(f"{BASE}/{args.case}.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
