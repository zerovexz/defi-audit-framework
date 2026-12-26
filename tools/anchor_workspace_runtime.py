"""Grade two-program Anchor CPI, cancellation rollback and a subsequent authorized renewal."""
from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parent))
import anchor_workspace_observer as observer
from advanced_acceptances import binding
from foundation import Blocked,bounded_read
from package_preparation import encoded
from product_acceptance import put

ROOT=observer.ROOT
BASE=ROOT/"research/executable-assurance/cpi-runtime"
ARTIFACTS="research/executable-assurance/anchor-workspace-build.jsonl"
GRAPH="research/executable-assurance/anchor-workspace-graph.json"
MANIFEST="fixtures/anchor-cpi-workspace/workspace-approval.json"
LOCK="research/executable-assurance/anchor-workspace.lock"
RUNNER="tools/run_anchor_workspace_runtime.sh"
CALLEE=bytes([181]*32).hex()
ROUTER=bytes([182]*32).hex()
BOOK=bytes([183]*32).hex()
RECEIPT=bytes([184]*32).hex()
PAYER=observer.single.token.PAYER
AUTHORITY=observer.single.token.AUTHORITY
LAMPORTS=observer.single.token.LAMPORTS


def relative(file):
    return file.relative_to(ROOT).as_posix()


def reference(dependency):
    def account(label,value):
        return (sha256(b"account:"+label).digest()[:8]+bytes.fromhex(AUTHORITY)+value.to_bytes(8,"little")).hex()
    keys=[("authority",AUTHORITY,"00"*32,""),("book",BOOK,CALLEE,account(b"CreditBook",5)),
          ("receipt",RECEIPT,ROUTER,account(b"RoutingReceipt",5))]
    setup=[{"id":name,"key":key,"owner":owner,"lamports":LAMPORTS,"data_size":len(raw)//2,"data_hex":raw}
           for name,key,owner,raw in keys]
    before=[{"address":PAYER,"exists":True,"owner":"00"*32,"lamports":10**9,"executable":False,"data":""}]
    before.extend({"address":row["key"],"exists":True,"owner":row["owner"],"lamports":row["lamports"],
                   "executable":False,"data":row["data_hex"]} for row in setup)
    accounts=[{"key":key,"writable":key in (BOOK,RECEIPT),"signer":key==AUTHORITY}
              for key in (BOOK,AUTHORITY,CALLEE,RECEIPT)]
    transaction_tag=sha256(b"global:settle").digest()[:8]
    actions,expected=[],[]
    for name,value,confirmed in (("confirmed",21,True),("cancelled",44,False),("recovery",34,True)):
        data=transaction_tag+value.to_bytes(8,"little")+bytes([confirmed])
        actions.append({"id":name,"signers":[11],"instructions":[{"data":data.hex(),"accounts":accounts}]})
        after=deepcopy(before)
        after[0]["lamports"]-=10_000
        result={"status":"committed" if confirmed else "rejected","fee":10_000}
        if confirmed:
            after[2]["data"]=account(b"CreditBook",value)
            after[3]["data"]=account(b"RoutingReceipt",value)
        else:
            result.update(kind="custom",code=6000,index=0)
        expected.append({"scenario":"cpi-settlement","id":name,"program":ROUTER,"before":before,
                         "after_simulation":before,"after":after,"outcome":result})
        before=after
    return {"schema":1,"dependency_elf_hex":dependency.hex(),
            "scenarios":[{"id":"cpi-settlement","accounts":setup,"transactions":actions}]},expected


def prepare():
    rows=list(map(json.loads,(ROOT/ARTIFACTS).read_bytes().splitlines()))
    graph,*builds=rows
    if graph!=json.loads((ROOT/GRAPH).read_bytes()) or graph["manifest_sha256"]!=binding(MANIFEST)["sha256"] or graph["lock_sha256"]!=binding(LOCK)["sha256"]:
        raise Blocked("anchor_workspace_compiler_graph_mismatch")
    if len(builds)!=2 or {row["name"] for row in builds}!=graph["members"].keys():
        raise Blocked("anchor_workspace_missing_build_members")
    image={}
    for row in builds:
        raw=b64decode(row["base64"],validate=True)
        if (row["program_id"]!=graph["members"][row["name"]]["program_id"] or len(raw)>1024*1024
                or len(raw)!=row["bytes"] or sha256(raw).hexdigest()!=row["sha256"]
                or raw[:6]!=bytes([127,69,76,70,2,1]) or int.from_bytes(raw[18:20],"little")!=263):
            raise Blocked("anchor_workspace_compiler_elf_mismatch")
        image[row["program_id"]]=raw
    host=json.loads((observer.BASE/"build.json").read_bytes())
    for item in (host["observer"],*host["inputs"]):
        if binding(item["path"])!=item:
            raise Blocked("anchor_workspace_observer_source_changed")
    cases,expected=reference(image[observer.BOOK])
    for name,raw in (("cases.json",encoded(cases)),("expected.json",encoded(expected)),("program.so",image[observer.ROUTER])):
        put(BASE/name,raw)
    approved={"schema":1,"scope":"Project-owned two-program Anchor workspace, explicit educational CPI/account observations.",
              "programs":{"router":observer.ROUTER,"callee":observer.BOOK},"loader":"BPFLoader2111111111111111111111111111111111",
              "bindings":{"observer":host["observer"],"program":binding(relative(BASE/"program.so")),
                          "cases":binding(relative(BASE/"cases.json"))},
              "evidence":[binding(name) for name in (ARTIFACTS,GRAPH,MANIFEST,LOCK,RUNNER,"tools/token_base_worker.py",
                         relative(Path(__file__).resolve()),relative(BASE/"expected.json"),relative(observer.BASE/"build.json"))]}
    raw=encoded(approved)
    put(BASE/"approval.json",raw)
    return {"approval_sha256":sha256(raw).hexdigest()}


def approval(pin):
    raw=bounded_read(BASE/"approval.json",65536)
    if sha256(raw).hexdigest()!=pin:
        raise Blocked("anchor_workspace_runtime_approval_changed")
    current=json.loads(raw)
    if any(binding(row["path"])!=row for row in [*current["bindings"].values(),*current["evidence"]]):
        raise Blocked("anchor_workspace_runtime_input_changed")
    return current


def stage(jail,pin):
    current=approval(pin)
    for key,name in (("observer","bin/observer"),("cases","cases.json"),("program","program.so")):
        path=jail/name
        path.write_bytes((ROOT/current["bindings"][key]["path"]).read_bytes())
        path.chmod(0o555 if key=="observer" else 0o444)
    target=jail/"binding.json"
    target.write_bytes(encoded(current))
    target.chmod(0o444)


def grade(text,expected):
    rows=[json.loads(line) for line in text.splitlines()]
    if [row["id"] for row in rows]!=[wanted["id"] for wanted in expected]:
        raise Blocked("anchor_workspace_cpi_case_set")
    comparisons=0
    differences=[]
    for row,wanted in zip(rows,expected,strict=True):
        for key in ("id","scenario","program","before","after_simulation","after"):
            comparisons+=1
            if row[key]!=wanted[key]:
                differences.append([row["id"],key])
        for phase in ("simulation","result"):
            actual=row[phase]
            checks={key:actual.get(key)==value for key,value in wanted["outcome"].items()}
            logs=actual["logs"]
            checks["budget"]=0<actual["compute_units"]<=1_400_000
            checks["outer-invoked"]=f"Program {observer.ROUTER} invoke [1]" in logs
            checks["cpi-invoked"]=f"Program {observer.BOOK} invoke [2]" in logs
            checks["cpi-completed"]=f"Program {observer.BOOK} success" in logs
            comparisons+=len(checks)
            differences.extend([row["id"],phase,key] for key,passed in checks.items() if not passed)
    return {"schema":1,"status":"matched" if not differences else "mismatch","transactions":len(rows),
            "snapshots":3*len(rows),"comparisons":comparisons,
            "rolled_back":sum(row["outcome"]["status"]=="rejected" for row in expected),"differences":differences}


def execute(pin):
    approved=approval(pin)
    directory=ROOT/"runs/anchor-workspace-runtime"/uuid4().hex
    put(directory/"request.json",encoded({"approval":approved,"sha256":pin}))
    linux="/mnt/"+ROOT.as_posix()[0].lower()+ROOT.as_posix()[2:]
    child=subprocess.run(["wsl.exe","-d","Ubuntu-24.04","-u","root","--","/bin/bash",linux+"/"+RUNNER,pin],
                         capture_output=True,timeout=100)
    put(directory/"stdout.json",child.stdout)
    put(directory/"stderr.log",child.stderr)
    report={"run":relative(directory),"status":"incomplete","exit_code":child.returncode}
    try:
        raw=json.loads(child.stdout)
        if (child.returncode or child.stderr or raw["status"]!="observed" or raw["stderr"]
                or raw["binding"]!=approved or not raw["containment"]
                or not all(item is True for item in raw["containment"].values())):
            raise Blocked("anchor_workspace_runtime_incomplete")
        report.update(grade(raw["stdout"],json.loads((BASE/"expected.json").read_bytes())))
    except (ValueError,TypeError,KeyError,Blocked) as exc:
        report["reason"]=str(exc)
    put(directory/"grade.json",encoded(report))
    return report


if __name__=="__main__":
    action,*args=sys.argv[1:]
    if action=="prepare":
        print(json.dumps(prepare()))
    elif action=="stage":
        stage(Path(args[0]),args[1])
    elif action=="run":
        result=execute(args[0])
        print(json.dumps(result))
        sys.exit(0 if result["status"]=="matched" else 2)
    else:
        sys.exit(2)
