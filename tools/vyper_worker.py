"""Compile a pinned Vyper fixture and deploy its creation code in an offline Forge test."""
from hashlib import sha256
import json
from pathlib import Path
import re

from amm_worker import measured


COMPILER = Path("/vyper_entry.py")
SOLC = Path("/bin/solc")
FORGE = Path("/bin/forge")
ROOT = Path("/models")
EXPECTED = (
    "test_InitializedNonempty()", "test_ExactShares()", "test_FractionRoundsDown()",
    "test_EmptyAssetBalanceRejected()", "test_UnrepresentedBackingRejected()", "test_AssetInputWidthRejected()",
)
ABI = [{"stateMutability": "pure", "type": "function", "name": "preview_deposit",
        "inputs": [{"name": name, "type": "uint256"} for name in ("assets", "total_supply", "managed_assets")],
        "outputs": [{"name": "", "type": "uint256"}]}]
MARKER = "APPROVED_VYPER_CREATION"


def compile_output(row, entry=None):
    if entry is None:
        header, bytecode = row["stdout"].splitlines()
        abi = json.loads(header)
    else:
        compiled = json.loads(row["stdout"])
        if any(item.get("severity") == "error" for item in compiled.get("errors", [])):
            raise ValueError("Vyper rejected the approved Standard JSON closure")
        contract, = compiled["contracts"][entry].values()
        abi = contract["abi"]
        bytecode = contract["evm"]["bytecode"]["object"]
    if abi != ABI or not re.fullmatch(r"0x(?:[a-f0-9]{2}){1,8192}", bytecode):
        raise ValueError("unexpected Vyper ABI or creation bytecode")
    return bytecode[2:]


def observed_tests(row):
    contract, = json.loads(row["stdout"]).values()
    results = contract["test_results"]
    if set(results) != set(EXPECTED):
        raise ValueError("unexpected Vyper test recorder cases")
    return [{"property": "E16-VYPER-SHARE-PREVIEW", "control": name,
             "matched": results[name]["status"] == "Success"} for name in EXPECTED]


def summary(rows, status, code, **fields):
    return {"tool": "vyper", "version": "0.4.3+commit.bff19ea2", "status": status, "code": code,
            "timeout_seconds": 6, "outcomes": rows, **fields,
            "wall_ms": sum(row["wall_ms"] for row in rows),
            "child_cpu_ms": sum(row["child_cpu_ms"] for row in rows),
            "cumulative_child_peak_kib": max(row["cumulative_child_peak_kib"] for row in rows)}


def execute_admitted(invoke):
    if (ROOT / "AdmittedSettlement.json").is_file():
        import vyper_settlement_worker
        return dict(vyper_settlement_worker.execute(invoke, summary), tool="vyper-admitted")
    source = "AdmittedPreview.json" if (ROOT / "AdmittedPreview.json").is_file() else "AdmittedPreview.vy"
    return dict(execute(invoke, source), tool="vyper-admitted")


def execute(invoke, source_name="Preview.vy"):
    if not all(path.is_file() for path in (COMPILER, SOLC, FORGE)):
        return {"tool": "vyper", "status": "unavailable", "code": "optional_runtime_missing"}
    source = ROOT / source_name
    command = ("/bin/python3.12", "-I", "-S", "-B", str(COMPILER))
    compiler = (*command, "--disable-sys-path", "--evm-version", "cancun", "-f")
    entry = None
    if source.suffix == ".json":
        entry, = json.loads(source.read_bytes())["settings"]["outputSelection"]
        valid = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=source),
                         "vyper-preview", (*command, "--standard-json"), 6)
    else:
        valid = measured(invoke, "vyper-preview", (*compiler, "abi,bytecode", str(source)), 6)
    if valid["exit_code"] != 0 or valid["status"] != "completed":
        return summary([valid], "timed_out" if valid["status"] == "timed_out" else "failed", "vyper_compile_incomplete")
    try:
        code = compile_output(valid, entry)
    except (ValueError, KeyError, TypeError, AttributeError):
        return summary([valid], "failed", "vyper_compile_output_invalid")
    invalid = measured(invoke, "vyper-invalid", (*compiler, "bytecode", str(ROOT / "Invalid.vy")), 6)
    rows = [valid, invalid]
    rejected = (invalid["status"] == "completed" and invalid["exit_code"] == 1
                and "vyper.exceptions.TypeMismatch:" in invalid["stderr"])
    if not rejected:
        return summary(rows, "timed_out" if invalid["status"] == "timed_out" else "failed", "vyper_type_control_unverified")
    test_file = (ROOT / "Observe.t.sol").read_text(encoding="utf-8")
    if test_file.count(MARKER) != 1:
        return summary(rows, "failed", "vyper_recorder_template_invalid")
    target = Path("/scratch/vyper-review")
    (target / "test").mkdir(parents=True)
    (target / "test" / "Observe.t.sol").write_text(test_file.replace(MARKER, code), encoding="utf-8")
    (target / "foundry.toml").write_text(
        '[profile.default]\nsrc="src"\ntest="test"\noffline=true\nffi=false\nfs_permissions=[]\nlibs=[]\nevm_version="cancun"\n',
        encoding="ascii")
    replay = measured(invoke, "vyper-forge", (str(FORGE), "test", "--root", str(target), "--offline",
                                             "--use", str(SOLC), "--threads", "1", "--json"), 6)
    rows.append(replay)
    if replay["status"] == "timed_out":
        return summary(rows, "timed_out", "vyper_replay_timed_out")
    try:
        checks = observed_tests(replay)
    except (ValueError, KeyError, TypeError):
        return summary(rows, "failed", "vyper_replay_output_invalid")
    checks.insert(0, {"property": "E16-VYPER-TYPE-CONTROL", "control": "incompatible_return_type", "matched": True})
    ok = replay["exit_code"] == 0 and all(row["matched"] for row in checks)
    return summary(rows, "completed" if ok else "failed", "vyper_controls_verified" if ok else "vyper_controls_disagree",
                   checks=checks, source=sha256(source.read_bytes()).hexdigest(),
                   generated_sha256=sha256(bytes.fromhex(code)).hexdigest())
