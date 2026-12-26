"""Re-execute explicitly selected, previously approved educational source bytes."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"tools")]
import integrated_assessment as app
import package_preparation as prep
from foundation import Blocked

BASE="research/practical-assessment"
CASES={
    "lending":("credit-policy-independent","64c63006b405ca29fee7a0f0d49a618f5c2eca2e3480c4a920e7cfacb773f4f0"),
    "weighted":("integrated-n251","cfde09fc967595a32f4300b39d0b82f24d1effa0d92c5785448e85548246e777"),
    "perpetual":("integrated-n880","f45cf7e3e71e323c20525782d15f4f84ebe63f642cdec04148c21c9928276ab9"),
    "vyper":("offline-vyper-independent","69ce30272a275012f6162dcf95e37e79d10f611c334323fd567a382c75d8fda2"),
    "waterfall":("offline-settlement","38e048e7d4e83b3e1e7e722427457f203a66cf3ca56d66482918f270e220cd6b"),
    "native":("handover-native-go","3ca11b7fe4d33b5ee2129d000afb3e2b25b7ed7b3cb8e9b74cddb7a107e82c44"),
    "redemption":("settle-redemption-debit","6da5bf2426111ed9940d208bbf9621b1d9398f35dab5b0956c4a4322c5eecfb8"),
}


def read(path):
    return json.loads((ROOT/path).read_bytes())


def staged(case):
    name, previous=CASES[case]
    old=read(f"runs/integrated-assessments/{previous}/approval.json")
    path=f"specifications/preparations/{name}.json"
    expected=old["recipe"]
    if expected!=app.pin(ROOT,path):
        raise Blocked("practical_original_recipe_changed")
    original=read(path)
    fresh="practical-"+case
    new_path=f"specifications/preparations/{fresh}.json"
    recipe={**original,"project":fresh,"name":fresh}
    pin=prep.put(ROOT,new_path,recipe)
    state=old["complete_state_reference"]
    arguments=(ROOT,new_path,pin,*( (state["path"],state["sha256"]) if state else (None,None)))
    preview=app.preview(*arguments)
    # A new local assessment identity cannot widen the original source or authority.
    if (preview["preparation"]["source_digests"]!=old["preparation"]["source_digests"]
            or preview["preparation"]["manifest_sha256"]!=old["preparation"]["manifest_sha256"]
            or preview["preparation"]["interface"]!=old["preparation"]["interface"]
            or preview["complete_state_reference"]!=state
            or preview["status"]!="ready_for_review"):
        raise Blocked("practical_source_specification_or_approval_changed")
    return recipe, preview, arguments, previous


def execute(case, approval):
    recipe, preview, arguments, original=staged(case)
    if preview["approval_sha256"]!=approval:
        raise Blocked("practical_assessment_preview_changed")
    path=f"runs/integrated-assessments/{approval}/result.json"
    existed=(ROOT/path).is_file()
    tick=time.perf_counter()
    result=app.execute(*arguments[:3],approval,*arguments[3:])
    execution=round(time.perf_counter()-tick,6)
    prepared=preview["preparation"]
    files=recipe["files"]
    recorder=[]
    for name in files["tests"]:
        content=(ROOT/recipe["source"]/name).read_bytes()
        recorder.append({"path":name,"bytes":len(content),"lines":len(content.splitlines()),
                         "sha256":sha256(content).hexdigest()})
    return {"case":case,"route":recipe["route"],"original_approval":original,
            "assessment":app.pin(ROOT,path),"exports":result["exports"],
            "manual_input":{"configuration_fields":len(recipe),"locally_varied_fields":["name","project"],
                            "operator_package_choices":1,"retained_interface":recipe["interface"],
                            "source_entries":len(files["sources"]),"recorder_sources":recorder,
                            "fixed_adapter_recorder":not recorder,
                            "typed_checks":len(prepared["assertion_draft"]["checks"]),
                            "data_measurements":sum(len(p["measurements"]) for p in prepared["assertion_draft"]["packages"].values()),
                            "full_state_reference":preview["complete_state_reference"],
                            "new_source_or_recorder_files":0,"new_financial_reference_files":0,
                            "new_dependencies":0,"edited_core_files_for_this_package":0,
                            "human_active_seconds":None},
            "runtime":{"new_workflow":not existed,"elapsed_client_seconds":execution,"stored_timing":result["timing"]}}


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=CASES)
    parser.add_argument("--approval")
    args=parser.parse_args()
    if args.approval:
        receipt_path=f"{BASE}/{args.case}.json"
        if (ROOT/receipt_path).is_file():
            receipt=read(receipt_path)
            recipe,preview,arguments,_=staged(args.case)
            if args.approval!=preview["approval_sha256"]:
                raise Blocked("practical_assessment_preview_changed")
            if app.pin(ROOT,receipt["assessment"]["path"])!=receipt["assessment"]:
                raise Blocked("practical_assessment_receipt_changed")
        else:
            receipt=execute(args.case,args.approval)
            app.immutable(ROOT,receipt_path,receipt)
        print(json.dumps(receipt,sort_keys=True))
    else:
        _, preview, _, _=staged(args.case)
        print(json.dumps({"case":args.case,"approval":preview["approval_sha256"]}))
