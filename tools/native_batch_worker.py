"""Verify the approved versioned native batch accounting corpus in both runtimes."""
from hashlib import sha256
import json
from pathlib import Path

from amm_worker import measured
import native_cases


LIMIT = native_cases.LIMIT
# Starting balances, commit, postings, and independently reviewed final policy and balances.
CASES = (
    ((100, 20, 0), 1, ((0, 1, 25), (1, 2, 8)), "committed", (75, 37, 8)),
    ((25, 10, 5), 1, ((0, 1, 9), (2, 0, 6)), "rejected", (25, 10, 5)),
    ((4, LIMIT - 1, 5), 1, ((2, 0, 2), (0, 1, 2)), "rejected", (4, LIMIT - 1, 5)),
    ((21, 13, 1), 0, ((0, 2, 4), (1, 2, 9)), "cancelled", (21, 13, 1)),
    ((5, 0, 0), 1, ((0, 1, 5), (1, 2, 5)), "committed", (0, 0, 5)),
    ((4, LIMIT - 1, 5), 1, ((0, 1, 1), (2, 0, 5)), "committed", (8, LIMIT, 0)),
    ((1, 1, 1), 1, ((0, 1, 1), (3, 0, 1)), "rejected", (1, 1, 1)),
    ((9, 8, 7), 1, ((0, 2, 5), (2, 2, 1)), "rejected", (9, 8, 7)),
)


def input_frame(cases=CASES, protocol=1):
    lines = [f"{protocol} {len(cases)}"]
    for before, commit, postings, _, _ in cases:
        lines.append(" ".join(map(str, (*before, int(commit), len(postings)))))
        lines.extend(" ".join(map(str, posting)) for posting in postings)
    return "\n".join(lines) + "\n"


def decoded(output, count=len(CASES)):
    results = []
    for line in output.splitlines():
        status, *values = line.split()
        if status not in {"committed", "rejected", "cancelled"} or len(values) != 3:
            raise ValueError
        states = tuple(int(value) for value in values)
        if any(not 0 <= balance <= LIMIT for balance in states):
            raise ValueError
        results.append((status, states))
    if len(results) != count:
        raise ValueError
    return results


def execute_admitted(invoke):
    source = Path("/models") / native_cases.MANIFEST
    raw = source.read_bytes()
    package = native_cases.read(raw)
    if package["schema"] == 2:
        return journal(invoke, package, sha256(raw).hexdigest())
    names = [case["id"] for case in package["cases"]]
    return execute(invoke, native_cases.controls(package), labels=names, pin=sha256(raw).hexdigest())


def checkpoint(path, balances, sequence, pin):
    raw = json.dumps({"balances": balances, "sequence": sequence, "package": pin}, sort_keys=True).encode()
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(raw)
    temporary.replace(path)
    return sha256(raw).hexdigest()


def read_checkpoint(path, digest, sequence, pin):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("checkpoint digest changed")
    current = json.loads(raw)
    if current["sequence"] != sequence or current["package"] != pin or not native_cases.triple(current["balances"]):
        raise ValueError("checkpoint identity changed")
    return current["balances"]


def journal(invoke, package, pin):
    binaries = {"go": "/bin/native-batch-go", "rust": "/bin/native-batch-rust"}
    if not all(Path(path).is_file() for path in binaries.values()):
        return {"tool": "native-admitted", "status": "unavailable", "code": "optional_runtime_missing"}
    root = Path("/scratch")
    states = {engine: root / f"native-{engine}-checkpoint.json" for engine in binaries}
    digests = {engine: checkpoint(path, package["opening"], 0, pin) for engine, path in states.items()}
    reference = tuple(package["opening"])
    results = []
    outcomes = []
    failure = None
    for sequence, case in enumerate(package["transactions"]):
        status, next_reference = native_cases.expected(reference, case["commit"], case["postings"])
        observed = {}
        for engine, executable in binaries.items():
            try:
                consumed = digests[engine]
                state = read_checkpoint(states[engine], consumed, sequence, pin)
                source = root / "native-journal-frame.txt"
                source.write_text(input_frame(((state, case["commit"], case["postings"], None, None),)), encoding="ascii")
                outcome = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=source),
                                   f"native-journal-{engine}-{sequence}", (executable,), 3)
                outcomes.append(outcome)
                if outcome["status"] != "completed" or outcome["exit_code"] != 0:
                    failure = "timed_out" if outcome["status"] == "timed_out" else "failed"
                    break
                (result, closing), = decoded(outcome["stdout"], 1)
                digests[engine] = checkpoint(states[engine], closing, sequence + 1, pin)
                read_checkpoint(states[engine], digests[engine], sequence + 1, pin)
                observed[engine] = {"status": result, "balances": closing, "readback_sha256": digests[engine],
                                    "previous_sha256": consumed}
            except (ValueError, KeyError, TypeError, OSError):
                failure = "failed"
                break
        if failure:
            break
        matched = (all((item["status"], item["balances"]) == (status, next_reference) for item in observed.values())
                   and sum(next_reference) == sum(reference))
        results.append({"property": "P18-NATIVE-CHECKPOINT-REPLAY", "case": case["id"], "observed": observed,
                        "expected": (status, next_reference), "matched": matched})
        reference = next_reference
    passed = not failure and len(results) == len(package["transactions"]) and all(row["matched"] for row in results)
    return {"tool": "native-admitted", "version": "journal schema 2 / native wire 1",
            "status": "completed" if passed else failure or "failed", "checks": results, "outcomes": outcomes,
            "code": "native_journal_verified" if passed else "native_journal_incomplete",
            "specification_sha256": pin, "timeout_seconds": 3,
            "wall_ms": sum(row["wall_ms"] for row in outcomes), "child_cpu_ms": sum(row["child_cpu_ms"] for row in outcomes),
            "cumulative_child_peak_kib": max((row["cumulative_child_peak_kib"] for row in outcomes), default=0)}


def execute(invoke, cases=CASES, *, labels=None, pin=None):
    admitted = labels is not None
    tool_name = "native-admitted" if admitted else "native-batch"
    executables = {"go": "/bin/native-batch-go", "rust": "/bin/native-batch-rust"}
    if not all(Path(path).is_file() for path in executables.values()):
        return {"tool": tool_name, "status": "unavailable", "code": "optional_runtime_missing"}
    scratch = Path("/scratch")
    controls = {"valid": input_frame(cases), "malformed": input_frame(cases) + "1 0\n"}
    if admitted:
        controls["unsupported_version"] = input_frame(cases, protocol=2)
    frames = {name: scratch / f"{tool_name}-{name}.txt" for name in controls}
    for name, frame in controls.items():
        frames[name].write_text(frame, encoding="ascii")
    records = {}
    for engine, executable in executables.items():
        for control, source in frames.items():
            records[(engine, control)] = measured(
                lambda name, args, timeout: invoke(name, args, timeout, input_path=source),
                f"{tool_name}-{engine}-{control}", (executable,), 3)
    tools = list(records.values())
    row = {"tool": tool_name, "version": "protocol 1 / Go 1.27.2 / Rust 1.92.0",
           "status": "failed", "code": "native_batch_incomplete", "outcomes": tools,
           "timeout_seconds": 3, "wall_ms": sum(tool["wall_ms"] for tool in tools),
           "child_cpu_ms": sum(tool["child_cpu_ms"] for tool in tools),
           "cumulative_child_peak_kib": max(tool["cumulative_child_peak_kib"] for tool in tools)}
    if admitted:
        row["specification_sha256"] = pin
    if any(tool["status"] == "timed_out" for tool in tools):
        return dict(row, status="timed_out")
    if any(tool["status"] != "completed" for tool in tools):
        return row
    try:
        good = {name: decoded(records[(name, "valid")]["stdout"], len(cases)) for name in executables
                if records[(name, "valid")]["exit_code"] == 0}
        if set(good) != set(executables):
            return row
        checks = []
        for index, (before, _, _, status, expected) in enumerate(cases):
            states = {name: observed[index] for name, observed in good.items()}
            checks.append({"property": native_cases.PROPERTY if admitted else "P14-BATCH-ATOMICITY",
                           "case": labels[index] if admitted else index + 1, "expected": (status, expected),
                           "observed": states, "matched": all(state == (status, expected) and sum(state[1]) == sum(before)
                                                              for state in states.values())})
        for name in executables:
            for framing in (control for control in controls if control != "valid"):
                control = records[(name, framing)]
                check = {"property": native_cases.PROPERTY if admitted else "P14-BATCH-FRAMING", "engine": name,
                         "matched": control["exit_code"] == 2 and not control["stdout"]}
                if admitted:
                    check["control"] = framing
                checks.append(check)
        row["checks"] = checks
        if all(check["matched"] for check in checks):
            row.update(status="completed", code="native_batch_verified")
        else:
            row["code"] = "native_batch_disagreement"
    except (ValueError, KeyError, TypeError):
        pass
    return row
