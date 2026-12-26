"""Reconcile local settlement after a fresh process restores a bounded checkpoint."""
import hashlib
import json
from pathlib import Path

from amm_worker import measured
from receipt_worker import PROGRAM


def transfer(invoke, scratch, name, role, payload):
    path = scratch / (name + ".json")
    path.write_text(json.dumps(payload), encoding="ascii")
    return measured(lambda tool, args, timeout: invoke(tool, args, timeout, input_path=path),
                    name, (*PROGRAM, role), 2)


def decode(execution):
    if execution["status"] != "completed" or execution["exit_code"] != 0:
        raise ValueError
    return json.loads(execution["stdout"])


def execute(invoke):
    scratch = Path("/scratch")
    source = measured(invoke, "restart-source", (*PROGRAM, "source"), 2)
    stages = [source]
    row = {"tool": "receipt-restart", "version": "fixture checkpoint v1", "status": "failed",
           "code": "restart_incomplete", "outcomes": stages, "timeout_seconds": 2}
    try:
        first, second = decode(source)["packets"]
        frames = [dict(packet=packet, ready=True, final=True) for packet in (first, second)]
        saved = transfer(invoke, scratch, "receipt-checkpoint", "checkpoint", frames[:1])
        stages.append(saved)
        state = decode(saved)
        corrupt = dict(state, payload=dict(state["payload"], supply=8))
        rejected = transfer(invoke, scratch, "receipt-corrupt-resume", "resume",
                            {"checkpoint": corrupt, "deliveries": frames})
        stages.append(rejected)
        altered = json.dumps(corrupt["payload"], sort_keys=True, separators=(",", ":")).encode("ascii")
        coherent_wrong = dict(corrupt, sha256=hashlib.sha256(altered).hexdigest())
        wrong = transfer(invoke, scratch, "receipt-wrong-backing", "resume",
                         {"checkpoint": coherent_wrong, "deliveries": frames})
        stages.append(wrong)
        resumed = transfer(invoke, scratch, "receipt-valid-resume", "resume",
                           {"checkpoint": state, "deliveries": frames})
        stages.append(resumed)
        replay, delivery = decode(resumed)
        passed = {
            "corrupt_checkpoint_rejected": rejected["status"] == "completed" and rejected["exit_code"] == 2,
            "incorrect_backing_rejected": wrong["status"] == "completed" and wrong["exit_code"] == 2,
            "consumed_receipt_preserved": replay == {"outcome": "out_of_order", "supply": 7, "next_receipt": 2},
            "second_receipt_reconciled": delivery == {"outcome": "accepted", "supply": 12, "next_receipt": 3},
        }
        row["checks"] = [{"property": "O15-RECEIPT-RESTART", "control": case, "matched": outcome}
                         for case, outcome in passed.items()]
        if all(passed.values()):
            row.update(status="completed", code="restart_controls_verified")
        else:
            row["code"] = "restart_control_disagreed"
    except (ValueError, KeyError, TypeError):
        if any(stage["status"] == "timed_out" for stage in stages):
            row["status"] = "timed_out"
    return dict(row, wall_ms=sum(stage["wall_ms"] for stage in stages),
                child_cpu_ms=sum(stage["child_cpu_ms"] for stage in stages),
                cumulative_child_peak_kib=max(stage["cumulative_child_peak_kib"] for stage in stages))
