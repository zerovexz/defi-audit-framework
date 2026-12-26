"""Observe approved Anchor account updates on the separately built educational SBF program."""
from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parent))
import integrated_token2022 as token
from advanced_acceptances import binding
from foundation import Blocked, bounded_read
from package_preparation import encoded
from product_acceptance import put

ROOT = token.ROOT
BASE = ROOT / "research/systematic-assurance/anchor-runtime"
BUILD = "research/systematic-assurance/anchor-sbf-build.json"
GRAPH = "research/systematic-assurance/anchor-sbf-graph.json"
SOURCE = "fixtures/anchor-sbf-qualification/program.rs"
RUNNER = "tools/run_anchor_sbf_runtime.sh"
HOST_RUNNER = "tools/build_anchor_sbf_observer.sh"
PROGRAM_ID = "Cgy8m6ZmJbPC8fGoTgRxLSWyEUPpWzmrfbJX5kkeFdoJ"
PROGRAM = bytes([173] * 32).hex()
BOOK = bytes([174] * 32).hex()


def relative(path):
    return path.relative_to(ROOT).as_posix()


def stage_host(jail):
    token.stage_host(jail)
    main = jail / "app/src/main.rs"
    source = main.read_text(encoding="utf-8")
    original = "data: vec![0; size],"
    replacement = """data: if let Some(raw) = account["data_hex"].as_str() {
        let decoded = unhex(raw);
        assert_eq!(decoded.len(), size);
        decoded
    } else { vec![0; size] },"""
    if source.count(token.PROGRAM_TEXT) != 1 or source.count(original) != 1:
        raise Blocked("anchor_observer_translation_scope")
    main.write_text(source.replace(token.PROGRAM_TEXT, PROGRAM_ID).replace(original,replacement),encoding="utf-8")


def publish_host(path):
    binary = bounded_read(path,128 << 20)
    if binary[:6] != b"\x7fELF\x02\x01":
        raise Blocked("anchor_observer_not_elf")
    put(BASE / "observer", binary)
    inputs = [binding(name) for name in (*token.HOST_INPUTS[:4],HOST_RUNNER,relative(Path(__file__).resolve()))]
    put(BASE / "observer-build.json",encoded({"binary":binding(relative(BASE / "observer")),"inputs":inputs}))
    return {"observer_bytes":len(binary),"observer_sha256":sha256(binary).hexdigest()}


def reference():
    signatory = token.AUTHORITY
    account_tag = sha256(b"account:CreditBook").digest()[:8]
    instruction_tag = sha256(b"global:reconcile").digest()[:8]

    def book(value):
        return (account_tag + bytes.fromhex(signatory) + value.to_bytes(8,"little")).hex()

    setup = [
        {"id":"authority","key":signatory,"owner":"00"*32,"lamports":token.LAMPORTS,"data_size":0},
        {"id":"credit-book","key":BOOK,"owner":PROGRAM,"lamports":token.LAMPORTS,
         "data_size":48,"data_hex":book(5)},
    ]
    snapshots = [{"address":token.PAYER,"exists":True,"owner":"00"*32,"lamports":10**9,
                  "executable":False,"data":""}]
    snapshots.extend({"address":row["key"],"exists":True,"owner":row["owner"],"lamports":row["lamports"],
                      "executable":False,"data":row.get("data_hex","")} for row in setup)
    accounts = [{"key":BOOK,"writable":True,"signer":False},
                {"key":signatory,"writable":False,"signer":True}]
    transactions, expected = [], []
    for value in (17,41,0):
        case = f"reconcile-{value}"
        instruction = {"data":(instruction_tag+value.to_bytes(8,"little")).hex(),"accounts":accounts}
        transactions.append({"id":case,"instructions":[instruction],"signers":[11]})
        before = deepcopy(snapshots)
        snapshots[0]["lamports"] -= 10_000
        snapshots[2]["data"] = book(value)
        expected.append({"scenario":"anchor-credit-book","id":case,"program":PROGRAM,"before":before,
                         "after_simulation":before,"after":deepcopy(snapshots),"fee":10_000})
    return {"schema":1,"scenarios":[{"id":"anchor-credit-book","accounts":setup,"transactions":transactions}]},expected


def prepare():
    receipt = json.loads((ROOT / BUILD).read_bytes())
    graph = json.loads((ROOT / GRAPH).read_bytes())
    image = b64decode(receipt["base64"], validate=True)
    if (len(image) != receipt["bytes"] or len(image) > 1024*1024 or image[:4] != b"\x7fELF"
            or sha256(image).hexdigest() != receipt["sha256"]
            or graph["source_sha256"] != binding(SOURCE)["sha256"] or graph["unreviewed_build_targets"]):
        raise Blocked("anchor_sbf_compile_evidence_changed")
    host = json.loads((BASE / "observer-build.json").read_bytes())
    if any(binding(row["path"]) != row for row in [host["binary"],*host["inputs"]]):
        raise Blocked("anchor_observer_build_changed")
    cases, expected = reference()
    for name,value in (("cases.json",encoded(cases)),("expected.json",encoded(expected)),("program.so",image)):
        put(BASE / name,value)
    approved = {"schema":1,"program_id":PROGRAM,"loader":"BPFLoader2111111111111111111111111111111111",
                "authorization":"Finite approved local Anchor account updates.",
                "bindings":{"observer":host["binary"],"program":binding(relative(BASE/"program.so")),
                            "cases":binding(relative(BASE/"cases.json"))},
                "evidence":[binding(name) for name in (SOURCE,BUILD,GRAPH,RUNNER,"tools/token_base_worker.py",
                              relative(Path(__file__).resolve()),relative(BASE/"observer-build.json"),
                              relative(BASE/"expected.json"))]}
    raw = encoded(approved)
    put(BASE / "approval.json",raw)
    return {"approval_sha256":sha256(raw).hexdigest()}


def approval(pin):
    raw = (BASE / "approval.json").read_bytes()
    if sha256(raw).hexdigest() != pin:
        raise Blocked("anchor_runtime_approval_changed")
    value = json.loads(raw)
    if any(binding(row["path"]) != row for row in [*value["bindings"].values(),*value["evidence"]]):
        raise Blocked("anchor_runtime_input_changed")
    return value


def stage(jail,pin):
    value = approval(pin)
    for key,name in (("observer","bin/observer"),("cases","cases.json"),("program","program.so")):
        path = jail/name
        path.write_bytes((ROOT/value["bindings"][key]["path"]).read_bytes())
        path.chmod(0o555 if key == "observer" else 0o444)
    target = jail/"binding.json"
    target.write_bytes(encoded(value))
    target.chmod(0o444)


def grade(text,expected):
    rows = [json.loads(line) for line in text.splitlines()]
    if [row["id"] for row in rows] != [row["id"] for row in expected]:
        raise Blocked("anchor_runtime_case_set_changed")
    mismatches, comparisons = [], 0
    for actual, wanted in zip(rows,expected,strict=True):
        for name in ("id","scenario","program","before","after_simulation","after"):
            comparisons += 1
            if actual[name] != wanted[name]:
                mismatches.append([wanted["id"],name])
        for phase in ("simulation","result"):
            result = actual[phase]
            comparisons += 4
            if (result["status"] != "committed" or result["fee"] != wanted["fee"]
                    or not 1 <= result.get("compute_units",0) <= 1_400_000
                    or f"Program {PROGRAM_ID} success" not in result["logs"]):
                mismatches.append([wanted["id"],phase])
    return {"status":"matched" if not mismatches else "mismatch","transactions":len(rows),
            "snapshots":3*len(rows),"comparisons":comparisons,"differences":mismatches}


def run(pin):
    value = approval(pin)
    output = ROOT/"runs/anchor-sbf-runtime"/uuid4().hex
    put(output/"request.json",encoded({"approval":value,"sha256":pin}))
    linux = "/mnt/"+ROOT.as_posix()[0].lower()+ROOT.as_posix()[2:]
    child = subprocess.run(["wsl.exe","-d","Ubuntu-24.04","-u","root","--","/bin/bash",f"{linux}/{RUNNER}",pin],
                           capture_output=True,timeout=100)
    put(output/"stdout.json",child.stdout)
    put(output/"stderr.log",child.stderr)
    report = {"run":relative(output),"status":"incomplete","exit_code":child.returncode}
    try:
        raw = json.loads(child.stdout)
        if (child.returncode or child.stderr or raw["status"] != "observed" or raw["stderr"]
                or raw["binding"] != value or not raw["containment"]
                or not all(item is True for item in raw["containment"].values())):
            raise Blocked("anchor_runtime_observation_incomplete")
        report.update(grade(raw["stdout"],json.loads((BASE/"expected.json").read_bytes())))
    except (ValueError,TypeError,KeyError,Blocked) as exc:
        report["reason"] = str(exc)
    put(output/"grade.json",encoded(report))
    return report


if __name__ == "__main__":
    action,*args = sys.argv[1:]
    if action == "stage-host":
        stage_host(Path(args[0]))
    elif action == "publish-host":
        print(json.dumps(publish_host(Path(args[0]))))
    elif action == "stage":
        stage(Path(args[0]),args[1])
    elif action == "prepare":
        print(json.dumps(prepare()))
    elif action == "run":
        result = run(args[0])
        print(json.dumps(result))
        sys.exit(0 if result["status"] == "matched" else 2)
    else:
        sys.exit(2)
