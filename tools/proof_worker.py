"""Verify structured results for the fixed, test-only Groth16 circuit."""
import json
from pathlib import Path
import re

from amm_worker import measured


CONTROLS = ("correct_public_verified", "incorrect_public_rejected", "out_of_range_witness_rejected")


def decode_result(output):
    evidence = json.loads(output)
    if (type(evidence) is not dict or set(evidence) != {"constraints", "proof_sha256", *CONTROLS}
            or type(evidence["constraints"]) is not int or not 1 <= evidence["constraints"] <= 100
            or not re.fullmatch(r"[a-f0-9]{64}", evidence["proof_sha256"])
            or any(type(evidence[control]) is not bool for control in CONTROLS)):
        raise ValueError("invalid proof evidence")
    return evidence


def execute(invoke):
    binary = "/bin/gnark-proof"
    if not Path(binary).is_file():
        return {"tool": "gnark-groth16", "status": "unavailable", "code": "optional_runtime_missing"}
    row = measured(invoke, "gnark-groth16", (binary,), 6)
    row["version"] = "gnark 0.16.5 / BN254 Groth16"
    if row["status"] != "completed":
        return row
    try:
        if row["exit_code"] != 0:
            row.update(status="failed", code="proof_fixture_failed")
            return row
        evidence = decode_result(row["stdout"])
        row["checks"] = [{"property": "Q13-BOUNDED-SUM-PROOF", "control": control,
                          "matched": evidence[control]} for control in CONTROLS]
        row.update(constraints=evidence["constraints"], proof_sha256=evidence["proof_sha256"],
                   public_inputs=1, field="BN254 scalar field")
        if not all(evidence[control] for control in CONTROLS):
            row.update(status="failed", code="unexpected_proof_control")
    except (ValueError, KeyError, TypeError):
        row.update(status="failed", code="invalid_proof_output")
    return row
