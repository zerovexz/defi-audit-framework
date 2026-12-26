"""Check both Vyper component ABIs and capture linked local EVM state."""
from hashlib import sha256
import json
from pathlib import Path
import re

from amm_worker import measured


ABI = {
    "Custody.vy": {
        ("constructor", "", (), (), "nonpayable"),
        ("function", "appoint", ("address",), (), "nonpayable"),
        ("function", "add_funding", ("uint256",), (), "nonpayable"),
        ("function", "release", ("address", "uint256"), ("bool",), "nonpayable"),
        ("function", "settler", (), ("address",), "view"),
        ("function", "available", (), ("uint256",), "view"),
        ("function", "paid", ("address",), ("uint256",), "view"),
    },
    "Settlement.vy": {
        ("constructor", "", ("address",), (), "nonpayable"),
        ("function", "queue", ("address", "uint256"), (), "nonpayable"),
        ("function", "settle", (), (), "nonpayable"),
        ("function", "pending", ("address",), ("uint256",), "view"),
    },
}
MARKERS = {"Custody.vy": "APPROVED_CUSTODY_CREATION", "Settlement.vy": "APPROVED_SETTLEMENT_CREATION"}
EVENT = "0x7952d9bb503af0007ca8b93cd1543ff22dc11f4a3c71933168cdef8debdbf102"
SOURCE = Path("/models/AdmittedSettlement.json")


def compiled(row):
    result = json.loads(row["stdout"])
    if any(item.get("severity") == "error" for item in result.get("errors", [])):
        raise ValueError("Vyper rejected the approved closure")
    codes = {}
    for entry, expected in ABI.items():
        contract, = result["contracts"][entry].values()
        abi = contract["abi"]
        found = [(item["type"], item.get("name", ""), tuple(arg["type"] for arg in item["inputs"]),
                  tuple(arg["type"] for arg in item.get("outputs", ())), item["stateMutability"]) for item in abi]
        code = contract["evm"]["bytecode"]["object"]
        if len(found) != len(expected) or set(found) != expected or not re.fullmatch(r"0x(?:[a-f0-9]{2}){1,8192}", code):
            raise ValueError("Vyper settlement ABI or creation code mismatch")
        codes[entry] = code[2:]
    return codes


def recorded(row):
    results, = json.loads(row["stdout"]).values()
    tests = results["test_results"]
    if set(tests) != {"test_RecordObservations()"} or tests["test_RecordObservations()"]["status"] != "Success":
        raise ValueError
    logs = [event for event in tests["test_RecordObservations()"]["logs"] if event["topics"] == [EVENT]]
    if len(logs) != 19 or len({event["address"] for event in logs}) != 1:
        raise ValueError
    observations = []
    for index, event in enumerate(logs, 1):
        data = event["data"]
        if not re.fullmatch(r"0x[0-9a-f]{320}", data):
            raise ValueError
        cells = [int(data[i:i + 64], 16) for i in range(2, 322, 64)]
        if cells[0] != index or any(cells[2:]):
            raise ValueError
        observations.append({"row": index, "value": cells[1]})
    return observations


def execute(invoke, summary):
    resources = ("/vyper_entry.py", "/bin/solc", "/bin/forge")
    if not all(Path(path).is_file() for path in resources):
        return {"tool": "vyper", "status": "unavailable", "code": "optional_runtime_missing"}
    compilation = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=SOURCE),
                           "vyper-settlement-compile",
                           ("/bin/python3.12", "-I", "-S", "-B", "/vyper_entry.py", "--standard-json"), 6)
    if compilation["status"] != "completed" or compilation["exit_code"] != 0:
        state = "timed_out" if compilation["status"] == "timed_out" else "failed"
        return summary([compilation], state, "settlement_compiler_incomplete")
    try:
        codes = compiled(compilation)
        harness = Path("/models/SettlementObserve.t.sol").read_text(encoding="utf-8")
        for entry, marker in MARKERS.items():
            if harness.count(marker) != 1:
                raise ValueError
            harness = harness.replace(marker, codes[entry])
    except (ValueError, KeyError, TypeError, OSError):
        return summary([compilation], "failed", "settlement_abi_or_recorder_mismatch")
    target = Path("/scratch/vyper-settlement")
    (target / "test").mkdir(parents=True)
    (target / "test" / "Observe.t.sol").write_text(harness, encoding="utf-8")
    (target / "foundry.toml").write_text(
        '[profile.default]\nsrc="src"\ntest="test"\noffline=true\nffi=false\nfs_permissions=[]\nlibs=[]\nevm_version="cancun"\n',
        encoding="ascii")
    replay = measured(invoke, "vyper-settlement-forge", ("/bin/forge", "test", "--root", str(target), "--offline",
                                                       "--use", "/bin/solc", "--threads", "1", "--json", "-vv"), 6)
    if replay["status"] != "completed" or replay["exit_code"] != 0:
        state = "timed_out" if replay["status"] == "timed_out" else "failed"
        return summary([compilation, replay], state, "settlement_replay_incomplete")
    try:
        values = recorded(replay)
    except (ValueError, TypeError, KeyError):
        return summary([compilation, replay], "failed", "settlement_observations_incomplete")
    return summary([compilation, replay], "completed", "vyper_settlement_recorded", observations=values,
                   source=sha256(SOURCE.read_bytes()).hexdigest(),
                   manifest_sha256=Path("/models/SettlementManifest.sha256").read_text(encoding="ascii"),
                   component_bytecode_sha256={entry: sha256(bytes.fromhex(code)).hexdigest() for entry, code in codes.items()},
                   verified_component_abis=sorted(codes))
