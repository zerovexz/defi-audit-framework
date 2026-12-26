"""Measure the retained Token-2022 candidate's default state on new accounts in LiteSVM."""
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
BASE = ROOT / "research/offline-batch/token2022-default-state"
RUNNER = "tools/run_token2022_default_state.sh"
MINT, BEFORE_UPDATE, AFTER_UPDATE = [(bytes([n]) * 32).hex() for n in (71, 72, 73)]


def reference():
    authority, other, payer = token.AUTHORITY, token.OTHER, token.PAYER
    setup = [
        {"id": name, "key": key, "owner": owner, "lamports": token.LAMPORTS, "data_size": size}
        for name, key, owner, size in [
            ("authority", authority, "00" * 32, 0), ("owner", other, "00" * 32, 0),
            ("mint", MINT, token.PROGRAM, 171), ("first", BEFORE_UPDATE, token.PROGRAM, 165),
            ("second", AFTER_UPDATE, token.PROGRAM, 165),
        ]
    ]
    snapshots = [{"address": payer, "exists": True, "owner": "00" * 32,
                  "lamports": 10**9, "executable": False, "data": ""}]
    snapshots.extend({"address": row["key"], "exists": True, "owner": row["owner"],
                      "lamports": row["lamports"], "executable": False,
                      "data": bytes(row["data_size"]).hex()} for row in setup)
    indexed = {row["address"]: row for row in snapshots}
    transactions, expected = [], []

    def meta(key, writable=False, signer=False):
        return {"key": key, "writable": writable, "signer": signer}

    def instruction(raw, *accounts):
        return {"data": raw.hex(), "accounts": list(accounts)}

    def observe(ident, instructions, changes, signers=()):
        before = deepcopy(snapshots)
        fee = 5000 * (1 + len(signers))
        indexed[payer]["lamports"] -= fee
        for address, data in changes.items():
            indexed[address]["data"] = data
        outcome = {"status": "committed", "fee": fee}
        transactions.append({"id": ident, "instructions": instructions, "signers": list(signers)})
        expected.append({"scenario": "default-account-state", "id": ident, "program": token.PROGRAM,
                         "before": before, "after_simulation": before, "after": deepcopy(snapshots),
                         "simulation": outcome, "result": outcome})

    def mint(state):
        frozen_authority = "01000000" + authority
        base = token.packed_mint(0)[:-72] + frozen_authority
        return base + "00" * 83 + "0106000100" + f"{state:02x}"

    def account(state):
        base = token.packed_account(MINT, other, 0)
        return base[:216] + f"{state:02x}" + base[218:]

    def initialize_account(key):
        return instruction(bytes([18]) + bytes.fromhex(other), meta(key, True), meta(MINT))

    observe("initialize-mint", [
        instruction(bytes([28, 0, 2]), meta(MINT, True)),
        instruction(bytes([20, 6]) + bytes.fromhex(authority + "01" + authority), meta(MINT, True)),
    ], {MINT: mint(2)})
    observe("open-first-account", [initialize_account(BEFORE_UPDATE)], {BEFORE_UPDATE: account(2)})
    observe("set-default-initialized", [instruction(bytes([28, 1, 1]), meta(MINT, True),
                                                    meta(authority, signer=True))], {MINT: mint(1)}, [11])
    observe("open-second-account", [initialize_account(AFTER_UPDATE)], {AFTER_UPDATE: account(1)})
    return {"schema": 1, "scenarios": [{"id": "default-account-state", "accounts": setup,
                                      "transactions": transactions}]}, expected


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
        raise Blocked("default_state_approval_changed")
    approved = json.loads(raw)
    for row in [approved["expected"], approved["host_build"], *approved["inputs"],
                *approved["bindings"].values()]:
        if binding(row["path"]) != row:
            raise Blocked("default_state_input_changed")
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
    directory = ROOT / "runs/token2022-default-state" / uuid4().hex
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
            raise Blocked("default_state_runtime_incomplete")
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
        sys.exit("Usage: token2022_default_state.py prepare | run APPROVAL_SHA256")
