"""Replay a fixed source-to-destination settlement transcript across two processes."""
import json
from pathlib import Path

from amm_worker import measured


PROGRAM = ("/bin/python3.12", "-I", "-S", "-B", "/receipt_lab.py")
EXPECTED = (
    ("wrong_route", 0, 1),
    ("out_of_order", 0, 1),
    ("unavailable", 0, 1),
    ("unfinalized", 0, 1),
    ("bad_commitment", 0, 1),
    ("accepted", 7, 2),
    ("out_of_order", 7, 2),
    ("accepted", 12, 3),
)


def execute(invoke):
    source = measured(invoke, "receipt-source", (*PROGRAM, "source"), 2)
    if source["status"] != "completed" or source["exit_code"] != 0:
        return {"tool": "receipt-replay", "status": "failed", "code": "receipt_source_incomplete", "outcomes": [source]}
    try:
        record = json.loads(source["stdout"])
        first, second = record["packets"]
        if record["escrow"] != 12 or [row["units"] for row in (first, second)] != [7, 5]:
            raise ValueError
        deliveries = [
            dict(packet=packet, ready=ready, final=final) for packet, ready, final in
            ((record["other_lane"], True, True), (second, True, True), (first, False, True), (first, True, False),
             (dict(first, commitment="0" * 64), True, True), (first, True, True),
             (first, True, True), (second, True, True))
        ]
    except (ValueError, KeyError, TypeError):
        return {"tool": "receipt-replay", "status": "failed", "code": "receipt_source_invalid", "outcomes": [source]}
    path = Path("/scratch", "receipt-handoff.json")
    path.write_text(json.dumps(deliveries), encoding="ascii")
    destination = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=path),
                           "receipt-destination", (*PROGRAM, "destination"), 2)
    result = {"tool": "receipt-replay", "version": "local transcript v1", "status": "failed",
              "code": "receipt_destination_incomplete", "timeout_seconds": 2,
              "wall_ms": source["wall_ms"] + destination["wall_ms"],
              "child_cpu_ms": source["child_cpu_ms"] + destination["child_cpu_ms"],
              "cumulative_child_peak_kib": max(source["cumulative_child_peak_kib"], destination["cumulative_child_peak_kib"]),
              "outcomes": [source, destination]}
    if destination["status"] != "completed" or destination["exit_code"] != 0:
        return dict(result, status="timed_out") if destination["status"] == "timed_out" else result
    try:
        observed = json.loads(destination["stdout"])
        if len(observed) != len(EXPECTED):
            return result
        checks = [{"property": "O14-RECEIPT-RECOVERY", "case": i, "expected": expected,
                   "observed": row, "matched": (row["outcome"], row["supply"], row["next_receipt"]) == expected}
                  for i, (row, expected) in enumerate(zip(observed, EXPECTED), 1)]
        result["checks"] = checks
        if all(check["matched"] for check in checks):
            result.update(status="completed", code="receipt_transcript_verified")
        else:
            result["code"] = "receipt_transcript_disagreement"
    except (ValueError, KeyError, TypeError):
        pass
    return result
