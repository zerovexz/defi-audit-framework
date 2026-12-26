"""Replay held fixed native accounting data across the Go and Rust runners."""
import json
from pathlib import Path

from amm_worker import measured


MAX = 2**64 - 1
INPUTS = [
    (70, 30, 15, True, True), (70, 30, 15, False, False),
    (1, 0, 1, True, True), (1, 0, 2, True, False), (0, 1, 0, True, True),
    (5, MAX - 1, 1, True, True), (5, MAX - 1, 2, True, False),
    (MAX, 0, MAX, True, True), (MAX, MAX, 1, True, False),
    (57, 91, 29, True, True), (57, 91, 58, True, False),
    (0, 0, 1, True, False), (30, 70, 30, False, False), (MAX, 0, MAX, False, False),
]


def expected_states():
    rows = []
    for debit, credit, units, _, posted in INPUTS:
        credit_after = credit + units * posted
        rows.append([debit + credit - credit_after, credit_after])
    return rows


def execute(invoke):
    scratch = Path("/scratch")
    go = Path("/bin/native-ledger-go")
    rust = Path("/bin/native-ledger-rust")
    if not (go.is_file() and rust.is_file()):
        return {"tool": "native-parity", "status": "unavailable", "code": "native_runtime_missing"}
    go_input = scratch / "parity-go.json"
    rust_input = scratch / "parity-rust.txt"
    go_input.write_text(json.dumps([{"before": [debit, credit], "amount": amount, "commit": commit}
                                   for debit, credit, amount, commit, _ in INPUTS]), encoding="ascii")
    rust_input.write_text("".join(f"{debit} {credit} {amount} {int(commit)}\n"
                                  for debit, credit, amount, commit, _ in INPUTS), encoding="ascii")
    go_result = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=go_input),
                         "parity-go", (str(go),), 3)
    rust_result = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=rust_input),
                           "parity-rust", (str(rust),), 3)
    records = (go_result, rust_result)
    result = {"tool": "native-parity", "version": "fixture corpus v1", "status": "failed",
              "code": "native_parity_incomplete", "engines": ["go", "rust"],
              "wall_ms": sum(row["wall_ms"] for row in records),
              "child_cpu_ms": sum(row["child_cpu_ms"] for row in records),
              "cumulative_child_peak_kib": max(row["cumulative_child_peak_kib"] for row in records),
              "timeout_seconds": 3, "outcomes": list(records)}
    if any(row["status"] == "timed_out" for row in records):
        return dict(result, status="timed_out")
    if any(row["status"] != "completed" or row["exit_code"] != 0 for row in records):
        return result
    try:
        go_states = json.loads(go_result["stdout"])
        rust_states = [list(map(int, line.split())) for line in rust_result["stdout"].splitlines()]
    except (ValueError, KeyError, TypeError):
        return result
    expected = expected_states()
    if len(go_states) != len(expected) or len(rust_states) != len(expected):
        return result
    result["checks"] = [{"property": "P13-NATIVE-DIFFERENTIAL", "row": index, "reference": reference,
                         "go": go_state, "rust": rust_state, "matched": reference == go_state == rust_state}
                        for index, (reference, go_state, rust_state) in
                        enumerate(zip(expected, go_states, rust_states), 1)]
    if all(row["matched"] for row in result["checks"]):
        return dict(result, status="completed", code="native_parity_verified")
    return dict(result, code="native_parity_disagreement")
