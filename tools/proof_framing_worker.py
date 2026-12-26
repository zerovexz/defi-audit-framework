"""Verify the independently framed, local gnark control results."""
import json
from pathlib import Path

from amm_worker import measured


EXPECTED = {
    "correct": "accepted",
    "truncated": "invalid_encoding",
    "trailing": "trailing_bytes",
    "empty": "invalid_length",
    "wrong_public": "verification_failed",
    "wrong_key": "verification_failed",
}


def execute(invoke):
    executable = "/bin/gnark-framing"
    if not Path(executable).is_file():
        return {"tool": "gnark-framing", "status": "unavailable", "code": "optional_runtime_missing"}
    row = measured(invoke, "gnark-framing", (executable,), 6)
    row["version"] = "gnark 0.16.5 / BN254 Groth16"
    if row["status"] != "completed":
        return row
    try:
        raw = json.loads(row["stdout"])
        if row["exit_code"] != 0 or set(raw) != set(EXPECTED):
            raise ValueError
        row["checks"] = [{"property": "Q15-PROOF-FRAMING", "control": case,
                          "expected": expected, "observed": raw[case], "matched": raw[case] == expected}
                         for case, expected in EXPECTED.items()]
        if not all(item["matched"] for item in row["checks"]):
            row.update(status="failed", code="proof_control_disagreement")
    except (ValueError, KeyError, TypeError):
        row.update(status="failed", code="invalid_proof_output")
    return row
