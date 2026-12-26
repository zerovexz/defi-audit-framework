"""Freeze one reviewed stateful lending/quote sequence for multiple approved implementations."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"references"),str(ROOT/"tools"),str(ROOT/"src")]
from credit_policy import CreditBook
from package_preparation import encoded
from product_acceptance import put

BASES=("credit-policy-component","credit-policy-independent")
LABELS="tests/labels/credit-policy-independent.json"
REFERENCE="specifications/coverage/credit-policy-state.json"
INTERFACE="specifications/interfaces/credit-policy-admission.json"
REQ="collateral-transition-health"
CREDIT_STEPS=[
    (0,0,20,0),(1,0,10,0),(0,2,60,0),(1,2,31,0),(1,2,20,0),
    (2,5,3,0),(1,1,3,0),(2,5,4,0),(1,2,1,0),(0,3,20,0),
    (2,4,4,1),(0,1,4,0),(1,3,5,0),(1,1,1,0),(1,3,15,0),
    (2,5,9,0),(1,1,6,0),(2,4,6,1),(0,1,1,0),(0,3,40,0),(0,1,19,0),(2,4,7,0),
]
# The recorder emits exactly these financial witnesses in step and field order.
MEASURES={
    3:{6:"first-loan",14:"first-limit",10:"first-receipt",13:"opening-ledger-reconciles"},
    4:{7:"above-limit-second-debt"},
    5:{7:"second-loan",11:"second-receipt",12:"combined-debt"},
    6:{0:"last-fresh-tick"},
    9:{6:"stale-first-debt",7:"stale-second-debt",3:"stale-reserve"},
    10:{6:"stale-repayment-first-debt",3:"stale-repayment-reserve"},
    11:{1:"revised-quote",2:"revised-quote-time"},
    12:{4:"under-limit-withdrawal-preserves-collateral"},
    17:{5:"debt-free-withdrawal",7:"debt-free-scope-witness"},
    20:{3:"restored-reserve",12:"repaid-total-debt",13:"closing-ledger-reconciles"},
    22:{1:"unapproved-price-unchanged"},
}


def steps(labels):
    book=CreditBook()
    initial=book.snapshot()
    rng=Random(17041)
    actions=[]
    commands=list(CREDIT_STEPS)
    clock=9
    for _ in range(8):
        clock+=rng.randrange(1,5)
        who=rng.choice((0,1))
        commands.extend(((who,0,rng.randrange(1,40),0),(2,5,clock,0),(2,4,rng.randrange(1,12),1),
                         (who,2,rng.randrange(1,35),0),(who,3,rng.randrange(1,12),0)))
    for index,command in enumerate(commands,1):
        before=book.snapshot()
        accepted=book.apply(*command)
        after=book.snapshot()
        if index<=len(CREDIT_STEPS):
            assert accepted is labels["accepted"][index-1], (index,accepted)
        if str(index) in labels["vectors"]:
            assert after[:8]==labels["vectors"][str(index)], index
        assert after[8]-after[9]==after[12] and after[13]==250
        if not accepted:
            assert before==after
        actions.append({"id":index,"arguments":list(command),"accepted":accepted,"before":before,"after":after})
    return {"schema":1,"initial":initial,"actions":actions,"reference":"Exact rational credit and quote-time state machine"}


def outputs():
    label_raw=(ROOT/LABELS).read_bytes()
    labels=json.loads(label_raw)
    value=steps(labels)
    recorder="""// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {CreditPool} from "./CreditPool.sol";

contract ObserveCredit {
    event Observation(uint256 row,uint256 value,uint256 a,uint256 b,uint256 c);
    event Frame(uint256 step,bool afterOperation,uint256[16] values);
    event Call(uint256 step,uint256 who,uint256 op,uint256 amount,uint256 aux,bool accepted,bytes data);
    uint256 private row;

    function observe(CreditPool book,uint256 step,uint256 who,uint256 op,uint256 amount,uint256 aux) private {
        emit Frame(step,false,book.snapshot());
        (bool success,bytes memory response)=address(book).call(abi.encodeCall(book.act,(who,op,amount,aux)));
        emit Call(step,who,op,amount,aux,success,response);
        uint256[16] memory state=book.snapshot();
        emit Frame(step,true,state);
"""
    for step,fields in MEASURES.items():
        recorder+=f"        if (step == {step}) {{\n"
        for slot in fields:
            recorder+=f"            emit Observation(++row, state[{slot}], 0, 0, 0);\n"
        recorder+="        }\n"
    recorder+="    }\n\n    function test_RecordObservations() external {\n"
    recorder+="        CreditPool book = new CreditPool();\n        emit Frame(0,false,book.snapshot());\n"
    recorder+="".join("        observe(book, "+", ".join(map(str,[step["id"],*step["arguments"]]))+");\n" for step in value["actions"])
    recorder+="    }\n}\n"
    measurements,checks,order={ },[],[]
    def assertion(ident,left,right,relation="equal",when=None):
        return {"id":ident,"requirement":REQ,"purpose":"assessment",
                "assumptions":"Synthetic local reserves and authorized quote role. Fixed integer units.",
                "limit":"Applies to the named transition and registered policy in this trace.","when":when,
                "assert":{"left":left,"right":right,"relation":relation}}
    def fact(name):
        return {"fact":name}
    def quantity(amount,unit="credit-unit"):
        return {"value":amount,"unit":unit}
    for action in value["actions"]:
        for slot,name in MEASURES.get(action["id"],{}).items():
            unit="tick" if slot in (0,2) else "quote-unit" if slot==1 else "count" if slot in (10,11) else "credit-unit"
            order.append(name)
            measurements[name]={"origin":"independent_reference","property":"CREDIT-"+str(len(order)),"unit":unit}
            checks.append(assertion(name,fact(name),quantity(action["after"][slot],unit=unit)))
    checks.extend((
        assertion("pledged-loan-bound",fact("first-loan"),fact("first-limit"),"at_most"),
        assertion("observed-budget-fifty",fact("first-loan"),quantity(50),"at_most"),
        assertion("debt-conditioned-withdrawal",fact("debt-free-withdrawal"),quantity(0),when={
            "relation":"at_most","left":quantity(1),"right":fact("debt-free-scope-witness")}),
    ))
    interface={"schema":1,"route":"solidity","description":"Independently authored bounded lending and quote-clock policy.",
               "provenance":f"Independent frozen labels SHA-256 {sha256(label_raw).hexdigest()}.",
               "recording_order":order,"measurements":measurements,"checks":checks}
    files={f"assessments/{base}/contracts/ObserveCredit.t.sol":recorder.encode() for base in BASES}
    files.update({REFERENCE:encoded(value),INTERFACE:encoded(interface)})
    return files


if __name__=="__main__":
    action,=sys.argv[1:]
    if action not in {"freeze","verify"}:
        sys.exit(2)
    for target,data in outputs().items():
        if action=="freeze":
            put(ROOT/target,data)
        elif (ROOT/target).read_bytes()!=data:
            raise ValueError(f"credit trace binding changed: {target}")
        print(f"{sha256(data).hexdigest()} {target}")
