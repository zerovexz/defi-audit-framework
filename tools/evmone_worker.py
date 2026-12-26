"""Compare fixed concrete EVM return and revert semantics in evmone and offline Forge."""
from hashlib import sha256
import json
from pathlib import Path
import re

from amm_worker import measured


MODEL = Path("/models/words.json")
TEMPLATE = Path("/models/ObserveWords.sol")
LOADER = "/lib64/ld-linux-x86-64.so.2"
TOOL = Path("/bin/evmone")
LIB = Path("/evmone/libevmone.so.0.26")
FORGE = Path("/bin/forge")
SOLC = Path("/bin/solc")
TOPIC = "0x7952d9bb503af0007ca8b93cd1543ff22dc11f4a3c71933168cdef8debdbf102"
PROPERTY = "E18-CONCRETE-EVM-SEMANTICS"
RESULT = re.compile(r"(?m)^Result:\s+(success|revert)\s*$")
OUTPUT = re.compile(r"(?m)^Output:[ \t]+([a-f0-9]*)[ \t]*$")


def expected(case):
    if case["program"] == "reject":
        return "revert", "554e4954"
    raw = int(case["input"], 16)
    return "success", format(raw // 2, "064x")


def from_evmone(row):
    if row["status"] != "completed" or row["exit_code"] != 0:
        raise ValueError("incomplete evmone execution")
    result, output = RESULT.findall(row["stdout"]), OUTPUT.findall(row["stdout"])
    if len(result) != 1 or len(output) != 1 or len(output[0]) % 2:
        raise ValueError("incomplete evmone verdict")
    return result[0], output[0]


def from_forge(row, count):
    if row["status"] != "completed" or row["exit_code"] != 0:
        raise ValueError("incomplete Forge execution")
    unit, = json.loads(row["stdout"]).values()
    test = unit["test_results"]["test_RecordObservations()"]
    if test["status"] != "Success":
        raise ValueError("Forge recorder failed")
    logs = [item["data"] for item in test["logs"] if item.get("topics") == [TOPIC]]
    if len(logs) != count:
        raise ValueError("unexpected Forge recorder count")
    result = []
    for position, event in enumerate(logs, 1):
        if not re.fullmatch(r"0x[a-f0-9]{320}", event):
            raise ValueError("unexpected Forge recorder encoding")
        index, success, size, word, reserved = (int(event[offset:offset+64], 16) for offset in range(2, 322, 64))
        if index != position or success not in (0, 1) or size > 32 or reserved:
            raise ValueError("unexpected Forge recorder fields")
        result.append(("success" if success else "revert", word.to_bytes(32, "big")[:size].hex()))
    return result


def execute(invoke):
    if not all(path.is_file() for path in (TOOL, LIB, FORGE, SOLC)):
        return {"tool": "evmone", "status": "unavailable", "code": "optional_runtime_missing"}
    data = MODEL.read_bytes()
    model = json.loads(data)
    if not all(re.fullmatch(r"(?:[a-f0-9]{2}){1,32}", model[name]) for name in ("half", "reject")):
        return {"tool": "evmone", "status": "failed", "code": "bytecode_profile_invalid"}
    compiled = (TEMPLATE.read_text(encoding="utf-8").replace("HALVING_BYTECODE", model["half"])
                .replace("REJECTION_BYTECODE", model["reject"]))
    target = Path("/scratch/evm-replay")
    (target / "test").mkdir(parents=True)
    (target / "test/Observe.t.sol").write_text(compiled, encoding="utf-8")
    (target / "foundry.toml").write_text(
        '[profile.default]\nsrc="src"\ntest="test"\noffline=true\nffi=false\nfs_permissions=[]\nlibs=[]\nevm_version="cancun"\n',
        encoding="ascii")
    cases = model["cases"]
    outcomes = [measured(invoke, "evmone-" + case["id"], (LOADER, "--library-path", "/evmone",
                str(TOOL), "run", model[case["program"]], "--input", case["input"], "--gas", "10000", "--rev", "Cancun"),
                3) for case in cases]
    forge = measured(invoke, "forge-evmone-recorder", (str(FORGE), "test", "--root", str(target), "--offline",
                     "--use", str(SOLC), "--threads", "1", "--json", "-vv"), 6)
    outcomes.append(forge)
    row = {"tool": "evmone", "version": "0.26.0 / Forge 1.7.1", "status": "failed",
           "code": "evm_replay_incomplete", "outcomes": outcomes, "timeout_seconds": 6,
           "specification_sha256": sha256(data).hexdigest(),
           "wall_ms": sum(item["wall_ms"] for item in outcomes),
           "child_cpu_ms": sum(item["child_cpu_ms"] for item in outcomes),
           "cumulative_child_peak_kib": max(item["cumulative_child_peak_kib"] for item in outcomes)}
    if any(item["status"] == "timed_out" for item in outcomes):
        return dict(row, status="timed_out")
    try:
        replays = zip(cases, map(from_evmone, outcomes[:-1]), from_forge(forge, len(cases)))
        checks = [{"property": PROPERTY, "case": case["id"], "expected": expected(case),
                   "observed": {"evmone": external, "forge": foundry}, "matched": external == foundry == expected(case)}
                  for case, external, foundry in replays]
    except (ValueError, KeyError, TypeError):
        return row
    if all(check["matched"] for check in checks):
        return dict(row, status="completed", code="evm_replay_verified", checks=checks)
    return dict(row, code="evm_replay_disagreement", checks=checks)
