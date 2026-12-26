"""Fixture-specific ERC-4626 assertions and independent numerical comparison."""
import json
from pathlib import Path
import re
import resource
import sys
import time


CASES = {
    "testFuzz_CallerIndependent(uint16)": "pass",
    "test_CallerQuoteControl()": "fail",
    "test_RedemptionLimitControl()": "fail",
    "test_NoFeeLifecycle()": "pass",
    "test_DelegatedWithdrawalConsumesAllowance()": "pass",
    "test_RecordBlindObservations()": "pass",
}
OBSERVATION_TOPIC = "0x3eac5a71ce8d5dd4397d22c3bf7f3e1c8f78f1634a71c45afc1484194d29c5ab"


def elapsed(invoke, name, args, timeout):
    start = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = invoke(name, args, timeout)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(result, wall_ms=round((time.monotonic() - start) * 1000),
                child_cpu_ms=round((after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime) * 1000),
                cumulative_child_peak_kib=after.ru_maxrss)


def gather(invoke):
    result = elapsed(invoke, "forge-erc4626", ("/bin/forge", "test", "--root", "/erc",
                     "--offline", "--use", "/bin/solc", "--out", "/scratch/erc-out",
                     "--cache-path", "/scratch/erc-cache", "--threads", "1", "--json", "-vv"), 8)
    if result["status"] != "completed":
        return result
    try:
        suite, = json.loads(result["stdout"]).values()
        tests = suite["test_results"]
        statuses = {"Success": "pass", "Failure": "fail"}
        outcomes = {name: statuses[row["status"]] for name, row in tests.items()}
        if outcomes != CASES or result["exit_code"] != 1:
            raise ValueError
        if tests["testFuzz_CallerIndependent(uint16)"]["kind"]["Fuzz"]["runs"] != 64:
            raise ValueError
        if any("0x01" not in tests[name]["reason"] for name in CASES if CASES[name] == "fail"):
            raise ValueError
        measurements = {}
        for log in tests["test_RecordBlindObservations()"]["logs"]:
            topics, data = log["topics"], log["data"]
            if not topics or topics[0] != OBSERVATION_TOPIC:
                continue
            if len(topics) != 2 or not re.fullmatch(r"0x[0-9a-f]{128}", data):
                raise ValueError
            i = int(topics[1], 16)
            if i not in (1, 2, 3, 4) or i in measurements:
                raise ValueError
            measurements[i] = [int(data[2:66], 16), int(data[66:], 16)]
        if set(measurements) != {1, 2, 3, 4} or not (
            measurements[1][0] == measurements[1][1] and measurements[2][0] != measurements[2][1]
            and measurements[3][0] == measurements[3][1] and measurements[4][0] > measurements[4][1]
        ):
            raise ValueError
        result.update(outcomes=outcomes, observations=measurements, fuzz_runs=64)
    except (ValueError, KeyError, TypeError, AttributeError):
        result.update(status="failed", code="unexpected_erc4626_test_result")
    return result


def numerical():
    sys.path[0:0] = ["/packages/hypothesis.whl", "/packages/sortedcontainers.whl"]
    from hypothesis import Phase, find, given, settings, strategies as st
    from hypothesis.version import __version__
    samples = st.tuples(st.integers(0, 1000), st.integers(0, 1000), st.integers(0, 1000))
    control = settings(max_examples=160, database=None, derandomize=True, deadline=None,
                       phases=(Phase.generate, Phase.shrink))
    tested = 0

    def values(case):
        assets, total_shares, total_assets = case
        return assets * (total_shares + 1), total_assets + 1

    def floor_consistent(q, n, d):
        return q * d <= n < (q + 1) * d

    @control
    @given(samples)
    def compare_floor(case):
        nonlocal tested
        n, d = values(case)
        assert floor_consistent(n // d, n, d)
        tested += 1

    compare_floor()
    counterexample = find(
        samples,
        lambda case: not floor_consistent(-(-values(case)[0] // values(case)[1]), *values(case)),
        settings=control,
    )
    return {"tool": "hypothesis", "version": __version__, "abstract_model_only": True,
            "correct_cases": tested, "incorrect_control_found": True,
            "counterexample": list(counterexample)}


def execute(invoke, version):
    forge = version("erc-forge-version", "/bin/forge")
    solc = version("erc-solc-version", "/bin/solc")
    if not forge or "1.7.1" not in forge or not solc or "0.8.30" not in solc:
        return {"status": "blocked", "code": "erc4626_runtime_unavailable", "tools": []}
    checks = gather(invoke)
    records = [checks]
    if not all(Path(p).is_file() for p in ("/packages/hypothesis.whl", "/packages/sortedcontainers.whl")):
        records.append({"tool": "hypothesis", "status": "unavailable"})
    else:
        model = elapsed(invoke, "hypothesis", ("/bin/python3.12", "-I", "-S", "-B", "/erc_worker.py", "model"), 6)
        if model["status"] == "completed":
            try:
                data = json.loads(model["stdout"])
                if (model["exit_code"] != 0 or data["version"] != "6.151.9"
                        or data["correct_cases"] < 100 or data["incorrect_control_found"] is not True):
                    raise ValueError
                model["model"] = data
            except (ValueError, KeyError, TypeError):
                model.update(status="failed", code="unexpected_hypothesis_result")
        records.append(model)
    passed = all(row["status"] == "completed" for row in records)
    return {"status": "completed" if passed else "failed",
            "code": "erc4626_properties_observed" if passed else "erc4626_control_failed",
            "tools": records, "versions": {"forge": forge, "solc": solc}}


if __name__ == "__main__":
    print(json.dumps(numerical(), sort_keys=True))
