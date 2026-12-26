"""Reconcile the frozen fresh-source evaluation and its approved raw artifacts."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import assessment_portfolio as portfolio
from foundation import Blocked,bounded_read,local_path
import integrated_assessment as app
import native_source_draft as native

BASE="research/fresh-source"
EVAL="evaluation/fresh-source-expectations.json"


def bound(binding):
    if app.pin(ROOT,binding["path"])!=binding:
        raise Blocked("fresh_study_binding_changed")
    return json.loads(bounded_read(local_path(ROOT,binding["path"]),4<<20))


def assess(pin):
    frozen=bound({"path":EVAL,"sha256":pin})
    bindings=frozen["inputs"]
    for path, digest in bindings.items():
        bound({"path":path,"sha256":digest})
    if app.pin(ROOT,frozen["policy"]["path"])!=frozen["policy"]:
        raise Blocked("fresh_policy_changed")
    packages={}
    expected={}
    preparation={}
    for case,roles in frozen["roles"].items():
        prep=read(f"{BASE}/fresh-{case}-preparation.json")
        preparation[case]=prep
        start=f'runs/integrated-assessments/{prep["approval"]}'
        packages[case]={"assessment":app.pin(ROOT,start+"/result.json"),
                        "approval":app.pin(ROOT,start+"/approval.json"),"obligations":{}}
        spec=read(prep["spec_path"])
        for name,(requirement,status,checks) in roles.items():
            kind="unsupported" if status=="unsupported" else "typed"
            scope=(spec["scope"] if checks else "External asset delivery or independent market truth is outside this package's synthetic scope.")
            expected[case,name]=status
            packages[case]["obligations"][name]={"kind":kind,"requirement":requirement,"scope":scope,"checks":checks}
    declaration=app.immutable(ROOT,"evaluation/portfolios/fresh-source.json",
        {"schema":1,"description":"Explicit reviewed roles on newly prepared educational source.","packages":packages})
    outcomes=portfolio.assess(ROOT,declaration["path"],declaration["sha256"])
    measured={(case,name):value["verdict"] for case,row in outcomes["packages"].items() for name,value in row["obligations"].items()}
    claim_controls=[]
    for control in frozen["opposed_claims"]:
        case=control["case"]
        _,_,typed,_=portfolio.replay(ROOT,packages[case]["assessment"])
        rows={row["id"]:row for row in typed["checks"]}
        row=rows[control["id"]]
        actual=row.get("left")
        if type(actual) is not int or row["status"]!="satisfied":
            verdict="incomplete"
        else:
            verdict="verified" if actual==control["value"] else "discrepancy"
        label=("opposed",case+"-"+control["id"])
        measured[label]=verdict
        expected[label]=control["expected"]
        claim_controls.append({**control,"observed_value":actual,"verdict":verdict})
    receipt=read(f"{BASE}/native-execution.json")["receipt"]
    native_result=bound(receipt)
    native_approval=bound(native_result["approval"])
    native_raw=bound(native_result["stdout"])
    prep=read(f"{BASE}/fresh-native-preparation.json")
    preparation["native"]=prep
    approved=native.draft(ROOT,prep["spec_path"],bindings[prep["spec_path"]])
    if approved!=native_approval or native_result["status"]!="verified":
        raise Blocked("fresh_native_result_unverified")
    regraded_native=native.grade(ROOT,approved,native_raw)
    if native_result["cases"]!=regraded_native:
        raise Blocked("fresh_native_label_result_changed")
    for name,value in regraded_native.items():
        measured["native",name]=value
    for name,value in frozen["native_expected"].items():
        expected["native",name]=value
    if set(expected)!=set(measured):
        raise Blocked("fresh_evaluation_case_set_changed")
    score={"total":len(expected),"correct":sum(measured[k]==v for k,v in expected.items()),
           "false_positives":sum(measured[k]=="discrepancy" for k,v in expected.items() if v=="verified"),
           "required_abstentions":sum(v in {"unsupported","incomplete"} for v in expected.values()),
           "correct_abstentions":sum(measured[k]==v for k,v in expected.items() if v in {"unsupported","incomplete"}),
           "predictions":dict(Counter(measured.values())),"source_defect_recall":"not_measured",
           "source_defects_discovered":0}
    return {"schema":1,"frozen_expectations":{"path":EVAL,"sha256":pin},"preparation":preparation,
            "portfolio":outcomes,"native_evidence":{"receipt":receipt,"cases":regraded_native},
            "opposed_claim_controls":claim_controls,"score":score,
            "judgments":[{"case":c,"test":n,"expected":expected[c,n],"observed":measured[c,n]}
                         for c,n in sorted(expected)],"live_ai":"pending","network":False}


def read(path):
    return json.loads(bounded_read(local_path(ROOT,path),256<<10))


if __name__=="__main__":
    report=assess(sys.argv[1])
    record=app.immutable(ROOT,BASE+"/consolidated-evaluation.json",report)
    print(json.dumps({"score":report["score"],"evidence":record},sort_keys=True))
    sys.exit(0 if report["score"]["correct"]==report["score"]["total"] else 2)
