"""Measure retained Token-2022 NonTransferable conformance in the local LiteSVM jail."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import integrated_token2022 as token
from advanced_acceptances import binding
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put

ROOT = token.ROOT
BASE = ROOT / "research/reserve-settlement/token2022-non-transferable"
RUNNER = "tools/run_token2022_non_transferable.sh"
MINT, FIRST, SECOND = [(bytes([n])*32).hex() for n in (197,198,199)]


def reference():
    authority, owner, payer = token.AUTHORITY, token.OTHER, token.PAYER
    setup = [
        {"id":name,"key":key,"owner":program,"lamports":token.LAMPORTS,"data_size":size}
        for name,key,program,size in (
            ("issuer",authority,"00"*32,0),("recipient",owner,"00"*32,0),
            ("mint",MINT,token.PROGRAM,170),("first",FIRST,token.PROGRAM,174),
            ("second",SECOND,token.PROGRAM,174),
        )
    ]
    snapshots = [{"address":payer,"exists":True,"owner":"00"*32,"lamports":10**9,"executable":False,"data":""}]
    snapshots.extend({"address":row["key"],"exists":True,"owner":row["owner"],"lamports":row["lamports"],
                      "executable":False,"data":bytes(row["data_size"]).hex()} for row in setup)
    indexed={row["address"]:row for row in snapshots}
    transactions, expected = [], []

    def meta(key,writable=False,signer=False):
        return {"key":key,"writable":writable,"signer":signer}

    def instruction(raw,*accounts):
        return {"data":raw.hex(),"accounts":list(accounts)}

    def observe(ident,instructions,*,changes=None,issuer=False,code=None):
        before=deepcopy(snapshots)
        fee=10000 if issuer else 5000
        indexed[payer]["lamports"]-=fee
        for key,data in (changes or {}).items():
            indexed[key]["data"]=data
        result={"status":"committed" if code is None else "rejected","fee":fee}
        if code is not None:
            result.update(kind="custom",code=code,index=0)
        transactions.append({"id":ident,"instructions":instructions,"signers":[11] if issuer else []})
        expected.append({"scenario":"non-transferable","id":ident,"program":token.PROGRAM,
                         "before":before,"after_simulation":before,"after":deepcopy(snapshots),
                         "simulation":result,"result":result})

    def mint(supply):
        return token.packed_mint(supply)+"00"*83+"0109000000"

    def holder(user,amount):
        return token.packed_account(MINT,user,amount)+"020d00000007000000"

    observe("initialize-non-transferable",[
        instruction(bytes([32]),meta(MINT,True)),
        instruction(bytes([20,6])+bytes.fromhex(authority+"00"),meta(MINT,True)),
        instruction(bytes([18])+bytes.fromhex(authority),meta(FIRST,True),meta(MINT)),
        instruction(bytes([18])+bytes.fromhex(owner),meta(SECOND,True),meta(MINT)),
    ],changes={MINT:mint(0),FIRST:holder(authority,0),SECOND:holder(owner,0)})
    observe("issue-units",[
        instruction(b"\x07"+(8).to_bytes(8,"little"),meta(MINT,True),meta(FIRST,True),meta(authority,signer=True)),
    ],changes={MINT:mint(8),FIRST:holder(authority,8)},issuer=True)
    observe("ordinary-transfer-disabled",[
        instruction(b"\x0c"+(2).to_bytes(8,"little")+b"\x06",
                    meta(FIRST,True),meta(MINT),meta(SECOND,True),meta(authority,signer=True)),
    ],issuer=True,code=37)
    observe("retire-units",[
        instruction(b"\x08"+(3).to_bytes(8,"little"),meta(FIRST,True),meta(MINT,True),meta(authority,signer=True)),
    ],changes={MINT:mint(5),FIRST:holder(authority,5)},issuer=True)
    return {"schema":1,"scenarios":[{"id":"non-transferable","accounts":setup,"transactions":transactions}]},expected


def relative(file):
    return file.relative_to(ROOT).as_posix()


def prepare():
    old, _ = token.approval()
    cases, expected = reference()
    put(BASE / "cases.json", encoded(cases))
    put(BASE / "expected.json", encoded(expected))
    inputs = [relative(Path(__file__).resolve()), RUNNER, "tools/token_base_worker.py",
              "tools/integrated_token2022.py", "src/token_base_evidence.py",
              "research/integrated-assessment-v1/solana/spl-token-2022-interface/upstream/src/extension/mod.rs",
              "research/integrated-assessment-v1/solana/spl-token-2022-interface/upstream/src/error.rs",
              "research/integrated-assessment-v1/solana/spl-token-2022/upstream/src/processor.rs",
              "research/integrated-assessment-v1/solana/spl-token-2022-interface/provenance.json",
              "research/integrated-assessment-v1/solana/spl-token-2022/provenance.json"]
    approved = {"schema": 1, "program_id": token.PROGRAM, "loader": old["loader"],
                "authorization": "Approved local educational extension conformance only.",
                "bindings": {**old["bindings"], "cases": binding(relative(BASE / "cases.json"))},
                "expected": binding(relative(BASE / "expected.json")),
                "host_build": old["host_build"],
                "inputs": [binding(name) for name in inputs]}
    put(BASE / "approval.json", encoded(approved))
    return {"approval_sha256": sha256(encoded(approved)).hexdigest()}


def approval(pin):
    raw = (BASE / "approval.json").read_bytes()
    if sha256(raw).hexdigest() != pin:
        raise Blocked("non_transferable_approval_changed")
    approved = json.loads(raw)
    for row in [approved["expected"], approved["host_build"], *approved["inputs"],
                *approved["bindings"].values()]:
        if binding(row["path"]) != row:
            raise Blocked("non_transferable_input_changed")
    return approved


def stage(jail, pin):
    approved = approval(pin)
    for key, name in (("observer", "bin/observer"), ("program", "program.so"), ("cases", "cases.json")):
        target = jail / name
        target.write_bytes((ROOT / approved["bindings"][key]["path"]).read_bytes())
        target.chmod(0o555 if key == "observer" else 0o444)
    target = jail / "binding.json"
    target.write_bytes(encoded(approved))
    target.chmod(0o444)


def execute(pin):
    approved = approval(pin)
    directory = ROOT / "runs/token2022-non-transferable" / uuid4().hex
    put(directory / "request.json", encoded({"approval": approved, "sha256": pin}))
    linux = "/mnt/" + ROOT.as_posix()[0].lower() + ROOT.as_posix()[2:]
    child = subprocess.run(["wsl.exe", "-d", "Ubuntu-24.04", "-u", "root", "--", "/bin/bash",
                            f"{linux}/{RUNNER}", pin], capture_output=True, timeout=100)
    put(directory / "stdout.json", child.stdout)
    put(directory / "stderr.log", child.stderr)
    report = {"schema": 1, "status": "incomplete", "exit_code": child.returncode,
              "run": relative(directory)}
    try:
        raw = json.loads(child.stdout)
        if (child.returncode or child.stderr or raw["status"] != "observed" or raw["stderr"]
                or raw["binding"] != approved or not raw["containment"]
                or any(checked is not True for checked in raw["containment"].values())):
            raise Blocked("non_transferable_runtime_incomplete")
        report.update(token.grade(raw["stdout"], json.loads((BASE / "expected.json").read_bytes())))
    except (Blocked, ValueError, KeyError) as error:
        report["reason"] = str(error)
    put(directory / "grade.json", encoded(report))
    return {**report, "differences": len(report.get("differences", []))}


if __name__ == "__main__":
    if sys.argv[1:] == ["prepare"]:
        print(json.dumps(prepare()))
    elif len(sys.argv) == 4 and sys.argv[1] == "stage":
        stage(Path(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "run":
        result = execute(sys.argv[2])
        print(json.dumps(result))
        sys.exit(0 if result["status"] == "matched_candidate" else 2)
    else:
        sys.exit("Usage: token2022_non_transferable.py prepare | run APPROVAL_SHA256")
