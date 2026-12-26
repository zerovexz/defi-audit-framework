"""Measure retained Token-2022 MintCloseAuthority conformance in the local LiteSVM jail."""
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
BASE = ROOT / "research/executable-assurance/token2022-mint-close"
RUNNER = "tools/run_token2022_mint_close.sh"
MINT, HOLDER = [(bytes([n]) * 32).hex() for n in (191, 192)]


def reference():
    authority, recipient, payer = token.AUTHORITY, token.OTHER, token.PAYER
    setup = [
        {"id":name,"key":key,"owner":owner,"lamports":token.LAMPORTS,"data_size":size}
        for name,key,owner,size in (
            ("authority",authority,"00"*32,0),("recipient",recipient,"00"*32,0),
            ("mint",MINT,token.PROGRAM,202),("holder",HOLDER,token.PROGRAM,165),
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

    def observe(ident,instructions,*,changes=None,signers=(),mint_closed=False,nonempty=False):
        before=deepcopy(snapshots)
        fee=5000*(1+len(signers))
        indexed[payer]["lamports"]-=fee
        for key,data in (changes or {}).items():
            indexed[key]["data"]=data
        if mint_closed:
            indexed[recipient]["lamports"]+=indexed[MINT]["lamports"]
            indexed[MINT].update(exists=False,owner=None,lamports=0,executable=False,data=None)
        result={"status":"rejected" if nonempty else "committed","fee":fee}
        if nonempty:
            result.update(kind="custom",code=28,index=0)
        transactions.append({"id":ident,"instructions":instructions,"signers":list(signers)})
        expected.append({"scenario":"mint-close-authority","id":ident,"program":token.PROGRAM,
                         "before":before,"after_simulation":before,"after":deepcopy(snapshots),
                         "simulation":result,"result":result})

    def mint(supply):
        return token.packed_mint(supply)+"00"*83+"0103002000"+authority

    def holder(supply):
        return token.packed_account(MINT,authority,supply)

    def quantity(op,amount,first,second):
        return instruction(bytes([op])+amount.to_bytes(8,"little"),meta(first,True),meta(second,True),meta(authority,signer=True))

    observe("initialize-close-authority",[
        instruction(bytes([25,1])+bytes.fromhex(authority),meta(MINT,True)),
        instruction(bytes([20,6])+bytes.fromhex(authority+"00"),meta(MINT,True)),
        instruction(bytes([18])+bytes.fromhex(authority),meta(HOLDER,True),meta(MINT)),
    ],changes={MINT:mint(0),HOLDER:holder(0)})
    observe("mint-units",[quantity(7,8,MINT,HOLDER)],changes={MINT:mint(8),HOLDER:holder(8)},signers=(11,))
    close=instruction(bytes([9]),meta(MINT,True),meta(recipient,True),meta(authority,signer=True))
    observe("mint-still-in-use",[close],signers=(11,),nonempty=True)
    observe("retire-units",[quantity(8,8,HOLDER,MINT)],changes={MINT:mint(0),HOLDER:holder(0)},signers=(11,))
    observe("close-empty-mint",[close],signers=(11,),mint_closed=True)
    return {"schema":1,"scenarios":[{"id":"mint-close-authority","accounts":setup,"transactions":transactions}]},expected


def relative(file):
    return file.relative_to(ROOT).as_posix()


def prepare():
    old, _ = token.approval()
    cases, expected = reference()
    put(BASE / "cases.json", encoded(cases))
    put(BASE / "expected.json", encoded(expected))
    inputs = [relative(Path(__file__).resolve()), RUNNER, "tools/token_base_worker.py",
              "tools/integrated_token2022.py", "src/token_base_evidence.py",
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
        raise Blocked("mint_close_approval_changed")
    approved = json.loads(raw)
    for row in [approved["expected"], approved["host_build"], *approved["inputs"],
                *approved["bindings"].values()]:
        if binding(row["path"]) != row:
            raise Blocked("mint_close_input_changed")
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
    directory = ROOT / "runs/token2022-mint-close" / uuid4().hex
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
            raise Blocked("mint_close_runtime_incomplete")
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
        sys.exit("Usage: token2022_mint_close.py prepare | run APPROVAL_SHA256")
