"""Check a pinned bounded relational journal with Alloy and SAT4J."""
from hashlib import sha256
import json
import os
from pathlib import Path

from amm_worker import measured
from tlc_worker import FLAGS, JAVA, LOADER


JAR = Path("/models/alloy.jar")
MODEL = Path("/models/Journal.als")
OUTPUT = Path("/scratch/alloy-review")
PURE_JAVA = (
    "-Dalloy.native.exe.electrod=NO", "-Dalloy.native.exe.nusmv=NO", "-Dalloy.native.exe.nuxmv=NO",
    "-Dalloy.native.exe.plingeling=NO", "-Dalloy.native.exe.yices=NO",
    "-Dalloy.native.lib.glucose=NO", "-Dalloy.native.lib.minisat=NO", "-Dalloy.native.lib.minisatprover=NO",
)
EXPECTED = {"accepted": "sat", "inconsistent": "unsat", "missingReconciliation": "sat"}


def verdicts(receipt):
    commands = receipt["commands"]
    if receipt["solver"].casefold() != "sat4j" or set(commands) != set(EXPECTED):
        raise ValueError("unexpected Alloy solver or commands")
    checks = []
    for name, expected in EXPECTED.items():
        row = commands[name]
        if (row["name"] != name or row["type"] != "run" or row["scopes"] != ["exactly 2 Receipt"]):
            raise ValueError("unexpected command scope")
        if "solution" not in row:
            actual = "unsat"
        elif (type(row["solution"]) is list and len(row["solution"]) == 1
              and type(row["solution"][0]["instances"]) is list and row["solution"][0]["instances"]):
            actual = "sat"
        else:
            raise ValueError("unexpected Alloy solution")
        checks.append({"property": "O16-JOURNAL-PARTITION", "control": name,
                       "expected": expected, "verdict": actual, "matched": actual == expected})
    return checks


def execute(invoke):
    if not JAVA.is_file() or not JAR.is_file():
        return {"tool": "alloy", "status": "unavailable", "code": "optional_runtime_missing"}
    version = "Alloy 6.2.0 / SAT4J / Temurin 17.0.17+10"
    entropy = Path("/scratch/alloy-entropy")
    entropy.write_bytes(os.urandom(4096))
    row = measured(invoke, "alloy", (
        LOADER, "--library-path", "/jre/lib:/jre/lib/server", "--argv0", str(JAVA), str(JAVA), *FLAGS,
        *PURE_JAVA, "-Djava.awt.headless=true", "-Duser.home=/scratch", "-Djava.security.egd=" + entropy.as_uri(),
        "-jar", str(JAR), "exec",
        "--quiet", "--command", "*", "--solver", "SAT4J", "--type", "none", "--output", str(OUTPUT),
        str(MODEL)), 8)
    entropy.unlink()
    row.update(tool="alloy", version=version, timeout_seconds=8,
               specification_sha256=sha256(MODEL.read_bytes()).hexdigest())
    if row["status"] == "timed_out":
        return row
    if row["exit_code"] != 0:
        return dict(row, status="failed", code="alloy_execution_failed")
    try:
        path = OUTPUT / "receipt.json"
        if path.stat().st_size > 32768:
            raise ValueError("oversized Alloy receipt")
        checks = verdicts(json.loads(path.read_bytes()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return dict(row, status="failed", code="alloy_receipt_invalid")
    if all(check["matched"] for check in checks):
        return dict(row, status="completed", code="relational_controls_verified", checks=checks)
    return dict(row, status="failed", code="relational_controls_disagree", checks=checks)
