"""Adapters for the approved AMM fixture. Only named local inputs are executed."""
from fractions import Fraction
import json
from math import floor
from pathlib import Path
import re
import time


CASES = {
    "testFuzz_Correct(uint16,uint16)": "pass",
    "test_FeeControl()": "fail",
    "test_ReserveControl()": "fail",
    "test_RecordObservations()": "pass",
}
CAMPAIGNS = {
    "CorrectBooking": {"echidna_reserve": True, "echidna_fees": True},
    "ReserveBooking": {"echidna_reserve": False, "echidna_fees": True},
    "FeeBooking": {"echidna_reserve": True, "echidna_fees": False},
}


def measured(invoke, name, args, timeout):
    import resource

    wall = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    row = invoke(name, args, timeout)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(row, wall_ms=round((time.monotonic() - wall) * 1000),
                child_cpu_ms=round((after.ru_utime + after.ru_stime -
                                    before.ru_utime - before.ru_stime) * 1000),
                cumulative_child_peak_kib=after.ru_maxrss)


def foundry(invoke):
    row = measured(invoke, "forge-amm", ("/bin/forge", "test", "--root", "/amm",
                   "--offline", "--use", "/bin/solc", "--out", "/scratch/amm-out",
                   "--cache-path", "/scratch/amm-cache", "--threads", "1", "--json", "-vv"), 5)
    if row["status"] != "completed":
        return row
    try:
        suite, = json.loads(row["stdout"]).values()
        tests = suite["test_results"]
        statuses = {"Success": "pass", "Failure": "fail"}
        outcomes = {name: statuses[data["status"]] for name, data in tests.items()}
        if outcomes != CASES or row["exit_code"] != 1:
            raise ValueError
        runs = tests["testFuzz_Correct(uint16,uint16)"]["kind"]["Fuzz"]["runs"]
        if runs != 64 or any("UnexpectedAccounting" not in tests[name]["reason"]
                             for name, status in CASES.items() if status == "fail"):
            raise ValueError
        samples = {}
        for log in tests["test_RecordObservations()"]["logs"]:
            data = log["data"]
            if len(log["topics"]) != 1 or not re.fullmatch(r"0x[0-9a-f]{384}", data):
                raise ValueError
            number, *sample = [int(data[i:i + 64], 16) for i in range(2, 386, 64)]
            if number in samples or not 1 <= number <= 6:
                raise ValueError
            samples[number] = sample
        if len(samples) != 6:
            raise ValueError
        row.update(observations=samples, outcomes=outcomes, fuzz_runs=runs)
    except (ValueError, KeyError, TypeError, AttributeError):
        row.update(status="failed", code="unexpected_amm_test_result")
    return row


def exact_model(samples):
    cases = []
    for number, (amount, observed_x, observed_y, observed_fees, observed_out) in sorted(samples.items()):
        if number % 2:
            x, y, accrued = 1_000_000, 2_000_000, 0
        if not 0 <= amount < 2**16:
            raise ValueError("amount outside the approved input domain")
        # Solve the constant-product equation for the next Y reserve, then round the output down.
        fee_fraction = Fraction(amount) * Fraction("0.003")
        fee = floor(fee_fraction)
        next_x = x + amount - fee
        out = floor(y - Fraction(x * y, next_x))
        next_y = y - out
        accrued += fee
        flags = []
        if (next_x, next_y, out) != (observed_x, observed_y, observed_out):
            flags.append("AMM-001")
        if accrued != observed_fees:
            flags.append("AMM-002")
        cases.append({"row": number, "properties": flags,
                      "expected": {"x": next_x, "y": next_y, "fees": accrued, "out": out},
                      "observed": {"x": observed_x, "y": observed_y, "fees": observed_fees, "out": observed_out}})
        x, y = next_x, next_y
    return cases


def campaign_verdict(stdout, exit_code, names):
    lines = stdout.splitlines()
    data = json.loads(lines[-1]) if lines else {}
    tests = data["tests"]
    # 2.4.0 names JSON rows "name" and reports unfinished shrinking as success.
    # Require the final budget counter, named falsification lines, and corroborating JSON counts.
    counters = [line for line in lines if re.search(r"\[status\] tests: \d+/2, fuzzing: 160/160,", line)]
    failures = set(re.findall(r"^\[[^\r\n]+\] \[Worker 0\] Test (echidna_\w+) falsified!$",
                              stdout, flags=re.MULTILINE))
    count = len(failures)
    if (len(counters) != 1 or f"tests: {count}/2," not in counters[0] or
            len(tests) != 2 or not failures <= names or type(data["seed"]) is not int or data["seed"] != 129 or
            data["error"] is not None or exit_code != int(count != 0)):
        raise ValueError
    states = []
    for test in tests:
        if test["type"] != "property" or test["error"] is not None:
            raise ValueError
        if test["status"] in {"shrinking", "solved"} and test["reason"] == "ReturnFalse" and test["transactions"]:
            states.append(False)
        elif test["status"] in {"fuzzing", "passed"} and test["reason"] is None:
            states.append(True)
        else:
            raise ValueError
    if states.count(False) != count:
        raise ValueError
    return {name: name not in failures for name in sorted(names)}


def campaign(invoke, contract, expected):
    row = measured(invoke, "echidna-" + contract, ("/bin/echidna", "/amm/checks/PoolProperties.sol",
                   "--contract", contract, "--config", "/amm/echidna.yaml", "--format", "json",
                   "--shrink-limit", "32", "--disable-slither", "--crytic-args",
                   "--compile-force-framework solc --solc /bin/solc",
                   "--solc-args", "--evm-version cancun --allow-paths /amm", "+RTS", "-N1", "-RTS"), 4)
    if row["status"] != "completed":
        return row
    try:
        verdicts = campaign_verdict(row["stdout"], row["exit_code"], set(expected))
        if verdicts != expected:
            raise ValueError
        row.update(controls=verdicts, seed=129, transaction_limit=160, sequence_length=8, workers=1)
    except (ValueError, KeyError, TypeError, AttributeError):
        row.update(status="failed", code="unexpected_echidna_result")
    return row


def execute(invoke, version):
    forge = version("amm-forge-version", "/bin/forge")
    solc = version("amm-solc-version", "/bin/solc")
    if not forge or "1.7.1" not in forge or not solc or "0.8.30" not in solc:
        return {"status": "blocked", "code": "amm_runtime_unavailable", "tools": []}
    tools = [foundry(invoke)]
    if tools[0]["status"] == "completed":
        started = time.monotonic()
        cases = exact_model(tools[0]["observations"])
        expected = [[], [], ["AMM-001"], ["AMM-001"], ["AMM-002"], ["AMM-002"]]
        tools.append({"tool": "fraction-amm", "model": cases, "code": "accounting_comparison",
                      "wall_ms": round((time.monotonic() - started) * 1000),
                      "status": "completed" if [case["properties"] for case in cases] == expected else "failed"})
    else:
        tools.append({"tool": "fraction-amm", "status": "skipped", "code": "measurements_missing"})
    versions = {"forge": forge, "solc": solc}
    if Path("/bin/crytic-compile").is_file() and Path("/bin/echidna").is_file():
        probe = invoke("amm-echidna-version", ("/bin/echidna", "--version", "+RTS", "-N1", "-RTS"), 2)
        if probe["exit_code"] == 0 and "2.4.0" in probe["stdout"]:
            versions.update(echidna=probe["stdout"].strip(), crytic_compile="0.3.11")
            tools.extend(campaign(invoke, contract, expected) for contract, expected in CAMPAIGNS.items())
        else:
            tools.append(dict(probe, status="unavailable", code="version_probe_failed"))
    else:
        tools.append({"tool": "echidna", "status": "unavailable", "code": "optional_runtime_missing"})
    good = all(tool["status"] == "completed" for tool in tools[:2])
    return {"status": "completed" if good else "failed",
            "code": "amm_controls_verified" if good else "amm_control_failed", "tools": tools, "versions": versions}
