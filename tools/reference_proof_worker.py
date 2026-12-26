"""Check externally generated, pinned Groth16 proofs in the existing offline jail."""
from hashlib import sha256
import json
from pathlib import Path

from amm_worker import measured


EXECUTABLE = Path("/bin/reference-proof")
BASE = Path("/models/reference-proof")
EXPECTED = {
    "multiply": True, "square": True, "different_input": False,
    "incompatible_key": False, "different_key_point": False, "noncanonical_public": False,
}
UPSTREAM = "Nethereum/Nethereum@cde9ee8d69a08f700398abfd5a8c5d1a7bbdfd3f"


def checks(raw):
    actual = json.loads(raw)
    if type(actual) is not dict or set(actual) != set(EXPECTED) or any(type(value) is not bool for value in actual.values()):
        raise ValueError("unexpected external proof result")
    return [{"property": "Q17-EXTERNAL-PROOF", "control": name, "expected": expected,
             "accepted": actual[name], "matched": actual[name] == expected} for name, expected in EXPECTED.items()]


def execute(invoke):
    if not EXECUTABLE.is_file():
        return {"tool": "reference-proof", "status": "unavailable", "code": "optional_runtime_missing"}
    outcome = measured(invoke, "reference-proof", (str(EXECUTABLE), str(BASE)), 4)
    if outcome["status"] == "timed_out":
        return outcome
    if outcome["status"] != "completed" or outcome["exit_code"] != 0:
        return dict(outcome, status="failed", code="external_proof_execution_failed")
    try:
        rows = checks(outcome["stdout"])
    except (ValueError, KeyError, TypeError):
        return dict(outcome, status="failed", code="external_proof_output_invalid")
    keys = {name: sha256((BASE / name / "verification_key.json").read_bytes()).hexdigest()
            for name in ("multiply", "square")}
    ok = all(row["matched"] for row in rows)
    return dict(outcome, status="completed" if ok else "failed",
                code="external_reference_verified" if ok else "external_reference_disagreement",
                version="Groth16 BN254 / gnark-crypto 1b28c4e97311",
                checks=rows, proof={"upstream": UPSTREAM, "key_sha256": keys, "schemes": ["snarkjs-json", "groth16-bn254"]})
