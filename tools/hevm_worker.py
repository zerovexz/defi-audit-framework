"""Check fixed pure EVM arithmetic equivalence with hevm and the existing Z3."""
from hashlib import sha256
import json
from pathlib import Path
import re

from amm_worker import measured


MODEL = Path("/models/half.json")
EXE = Path("/bin/hevm")
Z3 = Path("/bin/z3")
LAUNCH = Path("/hevm/launch.py")
PROPERTY = "E17-UNSIGNED-HALVING-EQUIVALENCE"


def verdict(result):
    if result["status"] != "completed":
        return "incomplete"
    stdout = result["stdout"]
    if (result["exit_code"] == 0 and "Contracts behave equivalently" in stdout
            and "No discrepancies found" in stdout):
        return "equivalent"
    if (result["exit_code"] == 1 and "Contracts do not behave equivalently" in stdout
            and "Not equivalent. The following inputs result in differing behaviours:" in stdout):
        return "different"
    return "incomplete"


def execute(invoke):
    if not all(path.is_file() for path in (EXE, Z3, LAUNCH)):
        return {"tool": "hevm", "status": "unavailable", "code": "optional_runtime_missing"}
    data = MODEL.read_bytes()
    model = json.loads(data)
    if any(not re.fullmatch(r"(?:[a-f0-9]{2}){1,32}", model[name]) for name in ("division", "shift", "quarter")):
        return {"tool": "hevm", "status": "failed", "code": "bytecode_profile_invalid"}
    rows = []
    for name, expected in (("shift", "equivalent"), ("quarter", "different")):
        run = measured(invoke, "hevm-" + name, ("/bin/python3.12", "-I", "-S", "-B", str(LAUNCH), "+RTS", "-N1", "-RTS", "equivalence", "--code-a", model["division"],
                       "--code-b", model[name], "--solver", "z3", "--num-solvers", "1",
                       "--max-buf-size", "5", "--max-iterations", "1", "--smt-timeout", "2"), 5)
        actual = verdict(run)
        rows.append(dict(run, property=PROPERTY, control=name, expected=expected, verdict=actual,
                         matched=actual == expected))
    ok = all(row["matched"] for row in rows)
    status = "completed" if ok else "timed_out" if any(row["status"] == "timed_out" for row in rows) else "failed"
    return {"tool": "hevm", "version": "0.58.0 / pinned Z3", "status": status, "checks": rows,
            "code": "evm_equivalence_controls_verified" if ok else "evm_equivalence_incomplete",
            "specification_sha256": sha256(data).hexdigest(),
            "wall_ms": sum(row["wall_ms"] for row in rows), "child_cpu_ms": sum(row["child_cpu_ms"] for row in rows),
            "cumulative_child_peak_kib": max(row["cumulative_child_peak_kib"] for row in rows), "timeout_seconds": 5}
