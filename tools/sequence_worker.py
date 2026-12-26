"""Fixture-specific Foundry and Medusa comparison, called inside the existing jail."""
import json
from pathlib import Path
import re
import resource
import time


CONTROLS = {"CorrectSequence": "pass", "IncorrectSequence": "fail"}
CAP = 512
LENGTH = 8
SEED = "0x000000000000000000000000000000000000000000000000000000000000005a"


def measured(invoke, name, args, timeout):
    wall = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = invoke(name, args, timeout)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record.update(wall_ms=round((time.monotonic() - wall) * 1000),
                  child_cpu_ms=round((after.ru_utime + after.ru_stime -
                                      before.ru_utime - before.ru_stime) * 1000),
                  child_cumulative_peak_kib=after.ru_maxrss)
    return record


def foundry(invoke):
    row = measured(invoke, "forge-sequence", ("/bin/forge", "test", "--root", "/sequence",
                   "--offline", "--use", "/bin/solc", "--out", "/scratch/seq-out",
                   "--cache-path", "/scratch/seq-cache", "--threads", "1",
                   "--fuzz-seed", SEED, "--json"), 7)
    if row["status"] != "completed":
        return row
    try:
        suites = json.loads(row["stdout"])
        suite, = suites.values()
        tests = suite["test_results"]
        correct = tests["testFuzz_Correct(uint256)"]
        incorrect = tests["testFuzz_Incorrect(uint256)"]
        runs = correct["kind"]["Fuzz"]["runs"]
        matches = (len(tests) == 2 and row["exit_code"] == 1 and runs == 64
                   and correct["status"] == "Success" and incorrect["status"] == "Failure"
                   and "0x01" in incorrect["reason"])
        if not matches:
            raise ValueError
        row.update(controls=CONTROLS, correct_sequences=runs, seed=SEED)
    except (ValueError, KeyError, TypeError, AttributeError):
        row.update(status="failed", code="unexpected_foundry_sequence_result")
    return row


def medusa(invoke, contract):
    corpus = Path("/scratch", contract + "-corpus")
    config = {
        "fuzzing": {
            "workers": 1, "testLimit": CAP, "timeout": 3, "shrinkLimit": 12,
            "callSequenceLength": LENGTH, "targetContracts": [contract],
            "coverageEnabled": True, "coverageFormats": ["lcov"],
            "corpusDirectory": str(corpus),
            "testing": {
                "stopOnFailedTest": True, "stopOnNoTests": True, "testViewMethods": False,
                "targetFunctionSignatures": [contract + ".advance(uint8,bool)"],
                "assertionTesting": {"enabled": True, "panicCodeConfig": {"failOnAssertion": True}},
                "propertyTesting": {"enabled": False}, "optimizationTesting": {"enabled": False},
            },
        },
        "compilation": {"platform": "solc", "platformConfig": {"target": "/sequence/src/StatefulVault.sol"}},
        "slither": {"useSlither": False},
    }
    path = Path("/scratch", contract + ".json")
    path.write_text(json.dumps(config), encoding="ascii")
    row = measured(invoke, "medusa-" + contract, ("/bin/medusa", "fuzz", "--config", str(path)), 5)
    if row["status"] != "completed":
        return row
    log = re.sub(r"\x1b\[[0-9;]*m", "", row["stdout"] + "\n" + row["stderr"])
    row["control"] = contract
    traces = len(re.findall(r"^\d+\) " + re.escape(contract) + r"\.advance\(", log, re.M))
    # Medusa's initial metrics print zero calls even after it later exercises a property.
    # Retain proof of runtime execution from LCOV hits, never just a PASSED banner.
    hit_lines = 0
    for path in corpus.rglob("*.info"):
        if path.stat().st_size > 65536:
            continue
        matching = False
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("SF:"):
                matching = line.endswith("StatefulVault.sol")
            hit = re.fullmatch(r"DA:(\d+),(\d+)(?:,.*)?", line)
            if matching and hit and 17 <= int(hit[1]) <= 34 and int(hit[2]) > 0:
                hit_lines += 1
    row.update(trace_steps=traces, covered_fixture_action_lines=hit_lines)
    test_record = re.escape(contract + ".advance(uint8,bool)")
    if (contract == "CorrectSequence" and row["exit_code"] == 0 and hit_lines > 0
            and re.search(r"\[PASSED\] Assertion Test: " + test_record, log)
            and "1 test(s) passed, 0 test(s) failed" in log):
        row["outcome"] = "pass"
    elif (contract == "IncorrectSequence" and row["exit_code"] == 7 and traces == 3
          and re.search(r"\[FAILED\] Assertion Test: " + test_record, log)
          and 'Log("SEQ-001")' in log and "panic: assertion failed" in log):
        row["outcome"] = "fail"
    else:
        row.update(status="failed", code="medusa_unexercised_or_unexpected")
    return row


def compare(invoke, version):
    forge = version("sequence-forge-version", "/bin/forge")
    solc = version("sequence-solc-version", "/bin/solc")
    medusa_version = version("sequence-medusa-version", "/bin/medusa")
    if not forge or "1.7.1" not in forge or not solc or "0.8.30" not in solc:
        return {"status": "blocked", "code": "sequence_runtime_unavailable", "tools": []}
    fc = foundry(invoke)
    tools = [fc]
    if medusa_version and "1.5.1" in medusa_version:
        tools.extend(medusa(invoke, contract) for contract in CONTROLS)
    else:
        tools.append({"tool": "medusa", "status": "unavailable", "code": "medusa_version_unavailable"})
    passed = len(tools) == 3 and all(tool["status"] == "completed" for tool in tools)
    return {"status": "completed" if passed else "failed",
            "code": "sequence_comparison_observed" if passed else "sequence_control_failed",
            "tools": tools, "versions": {"forge": forge, "solc": solc, "medusa": medusa_version},
            "property": "SEQ-001", "max_transitions_per_sequence": LENGTH, "per_arm_call_cap": CAP}
