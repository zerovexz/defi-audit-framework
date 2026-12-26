"""Freeze a reproducible stateful insurance sequence from exact and separately labeled models."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"references"),str(ROOT/"tools"),str(ROOT/"src")]
from shared_insurance import settle
from shared_insurance_assurance import fractions
from package_preparation import encoded
from product_acceptance import put

BASE="assessments/shared-insurance-sequence"
LABELS="tests/labels/insurance-sequence.json"
REFERENCE="specifications/coverage/insurance-state.json"
INTERFACE="specifications/interfaces/insurance-sequence.json"
REQUIREMENT="composition-accounting"
BENEFICIARIES=("amber","cedar","indigo")
MEASURED={1:"cash",2:"amber-debt",3:"cedar-debt",4:"indigo-debt",8:"amber-paid",9:"cedar-paid",
          10:"indigo-paid",13:"total-debt",15:"funding-reconciled"}


def trace(labels):
    actions=[]
    prior=[0]*16
    rng=Random(89201)
    steps=[(row["loss"],row["funding"]) for row in labels["epochs"]]
    steps.extend(([rng.randrange(12) for _ in BENEFICIARIES],rng.randrange(16)) for _ in range(18))
    for step,(amounts,funding) in enumerate(steps,1):
        loss=dict(zip(BENEFICIARIES,amounts,strict=True))
        before_debt=dict(zip(BENEFICIARIES,prior[2:5],strict=True))
        result=settle(before_debt,loss,prior[1],funding)
        expected=fractions({key:before_debt[key]+loss[key] for key in BENEFICIARIES},prior[1]+funding)
        assert result.payments==expected
        paid=[result.payments[key] for key in BENEFICIARIES]
        debt=[result.debts[key] for key in BENEFICIARIES]
        cumulative=[x+y for x,y in zip(prior[5:8],paid,strict=True)]
        after=[step,result.insurance,*debt,*cumulative,*paid,prior[11]+sum(amounts),prior[12]+funding,
               sum(debt),sum(cumulative),sum(cumulative)+result.insurance]
        if step<=len(labels["epochs"]):
            observed=labels["epochs"][step-1]
            assert (paid,debt,result.insurance,cumulative)==(observed["payment"],observed["debt"],observed["insurance"],observed["paid"])
        assert after[11]==after[13]+after[14] and after[12]==after[15]
        actions.append({"id":step,"arguments":[*amounts,funding],"accepted":True,"before":prior,"after":after})
        prior=after
    return {"schema":1,"initial":[0]*16,"actions":actions,"reference":"Exact Integer plus separate Fraction calculation"}


def artifacts():
    label_raw=(ROOT/LABELS).read_bytes()
    labels=json.loads(label_raw)
    value=trace(labels)
    steps=value["actions"]
    recorder="""// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {EducationalInsurance} from "./EducationalInsurance.sol";

contract ObserveInsurance {
    event Observation(uint256 row, uint256 value, uint256 a, uint256 b, uint256 c);
    event Frame(uint256 step, bool afterOperation, uint256[16] values);
    event Call(uint256 step, uint256 first, uint256 second, uint256 third, uint256 funding, bool accepted, bytes data);
    uint256 private row;

    function epoch(EducationalInsurance book, uint256 step, uint64 a, uint64 b, uint64 c, uint64 funding) private {
        emit Frame(step, false, book.snapshot());
        (bool success, bytes memory data) = address(book).call(abi.encodeCall(book.settle, ([a,b,c], funding)));
        emit Call(step, a, b, c, funding, success, data);
        uint256[16] memory state = book.snapshot();
        emit Frame(step, true, state);
        if (step <= 6) {
            uint256[9] memory slots = [uint256(1),2,3,4,8,9,10,13,15];
            for (uint256 i = 0; i < slots.length; ++i) emit Observation(++row, state[slots[i]], 0, 0, 0);
        }
    }

    function test_RecordObservations() external {
        EducationalInsurance book = new EducationalInsurance();
        emit Frame(0, false, book.snapshot());
"""
    recorder+="".join("        epoch(book, "+", ".join(map(str,[step["id"],*step["arguments"]]))+");\n" for step in steps)
    recorder+="    }\n}\n"
    order,measurements,checks=[],{},[]
    def fact(name):
        return {"fact":name}
    def limit(amount):
        return {"value":amount,"unit":"insurance-unit"}
    def check(name,left,right,relation="equal",when=None):
        return {"id":name,"requirement":REQUIREMENT,"purpose":"assessment",
                "assumptions":"Fixed beneficiaries and normalized nonnegative insurance units. No asset delivery.",
                "limit":"Comparison only applies to the bound epoch and observation.",
                "when":when,"assert":{"relation":relation,"left":left,"right":right}}
    for record in steps[:6]:
        for slot,name in MEASURED.items():
            ident=f'{record["id"]}-{name}'
            ident="epoch-"+ident
            order.append(ident)
            measurements[ident]={"origin":"independent_reference","property":"INSURE-"+str(len(order)),"unit":"insurance-unit"}
            checks.append(check(ident,fact(ident),limit(record["after"][slot])))
    checks.append(check("epoch-6-nonzero-claim-payout",fact("epoch-6-indigo-paid"),limit(0),when={
        "relation":"at_most","left":limit(1),"right":fact("epoch-6-total-debt")}))
    checks.append(check("epoch-2-budget-five",fact("epoch-2-total-debt"),limit(5),"at_most"))
    interface={"schema":1,"route":"solidity","description":"Independently specified multi-epoch insurance accounting.",
               "provenance":f"Separate numeric labels SHA-256 {sha256(label_raw).hexdigest()}.",
               "recording_order":order,"measurements":measurements,"checks":checks}
    return {f"{BASE}/contracts/ObserveInsurance.t.sol":recorder.encode(),REFERENCE:encoded(value),INTERFACE:encoded(interface)}


if __name__=="__main__":
    action,=sys.argv[1:]
    if action not in {"freeze","verify"}:
        sys.exit(2)
    for path,raw in artifacts().items():
        if action=="freeze":
            put(ROOT/path,raw)
        elif (ROOT/path).read_bytes()!=raw:
            raise ValueError(f"insurance sequence pin changed: {path}")
        print(f"{sha256(raw).hexdigest()} {path}")
