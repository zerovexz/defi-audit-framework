"""Adapters for the pinned synthetic lending fixture and its exact arithmetic model."""
import json
from pathlib import Path
import re
import resource
import sys
import time


CASES = {
    "testFuzz_Correct(uint16,uint16)": "pass",
    "test_InterestControl()": "fail",
    "test_ReserveControl()": "fail",
    "test_ZeroRate()": "pass",
    "test_RecordObservations()": "pass",
}
TOPIC = "0xd8d62d20676904494208b903bc29be3e1da90d58e814c433817c21b1e2d64e48"


def measured(invoke, name, args, timeout):
    wall = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    row = invoke(name, args, timeout)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    row.update(wall_ms=round((time.monotonic() - wall) * 1000),
               child_cpu_ms=round((after.ru_utime + after.ru_stime -
                                   before.ru_utime - before.ru_stime) * 1000),
               cumulative_child_peak_kib=after.ru_maxrss)
    return row


def foundry(invoke):
    row = measured(invoke, "forge-lending", ("/bin/forge", "test", "--root", "/lending",
                   "--offline", "--use", "/bin/solc", "--out", "/scratch/lending-out",
                   "--cache-path", "/scratch/lending-cache", "--threads", "1", "--json", "-vv"), 8)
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
        if runs != 64 or any("0x01" not in tests[name]["reason"] for name in CASES if CASES[name] == "fail"):
            raise ValueError
        samples = {}
        for log in tests["test_RecordObservations()"]["logs"]:
            topics, data = log["topics"], log["data"]
            if not topics or topics[0] != TOPIC:
                continue
            if len(topics) != 2 or not re.fullmatch(r"0x[0-9a-f]{256}", data):
                raise ValueError
            i = int(topics[1], 16)
            if i not in range(1, 7) or i in samples:
                raise ValueError
            samples[i] = [int(data[offset:offset + 64], 16) for offset in range(2, 258, 64)]
        if set(samples) != set(range(1, 7)):
            raise ValueError
        row.update(observations=samples, outcomes=outcomes, fuzz_runs=runs)
    except (ValueError, KeyError, TypeError, AttributeError):
        row.update(status="failed", code="unexpected_lending_test_result")
    return row


def exact_model(samples):
    sys.path[0:0] = ["/packages/sympy.whl", "/packages/mpmath.whl"]
    from sympy import Rational, Symbol, expand, floor, __version__

    # Counterflow-inspired split between initiation, preservation and nonvacuity.
    # These are reviewed equations over unbounded integers, with no imported model code.
    debt, interest, reserve = (Symbol(name, integer=True, nonnegative=True)
                               for name in ("debt", "interest", "reserve"))
    prior_income = Symbol("prior_income", integer=True, nonnegative=True)
    prior_reserves = Symbol("prior_reserves", integer=True, nonnegative=True)
    recorded_after = (debt + interest) - (prior_income + interest - reserve) - (prior_reserves + reserve)
    initial_residual = 1_000_000 - 0 - 0 - 1_000_000
    preserved = expand(recorded_after - (debt - prior_income - prior_reserves)) == 0
    mismatch = []
    details = []
    witness = False
    for key, sample in sorted(samples.items(), key=lambda item: int(item[0])):
        before, after, reserve_delta, supplier_delta = sample
        if any(type(n) is not int or not 0 <= n < 2**64 for n in sample):
            raise ValueError("invalid bounded observation")
        interest_expected = int(floor(Rational(before * 125, 10_000)))
        reserve_expected = int(floor(Rational(interest_expected * 2100, 10_000)))
        witness |= interest_expected > 0 and reserve_expected > 0
        failed = []
        if after - before != interest_expected:
            failed.append("LND-001")
        if reserve_delta != reserve_expected or supplier_delta != interest_expected - reserve_expected:
            failed.append("LND-002")
        mismatch.extend([int(key), prop] for prop in failed)
        details.append({"row": int(key), "expected_interest": interest_expected,
                        "expected_reserve": reserve_expected, "observed_interest": after - before,
                        "observed_reserve": reserve_delta, "observed_supplier": supplier_delta,
                        "failed_properties": failed})
    return {"tool": "sympy", "version": __version__, "abstract_model_only": True, "initiation": initial_residual == 0,
            "symbolic_preservation": bool(preserved), "nonvacuity_observed": witness,
            "mismatch": mismatch, "cases": details}


def execute(invoke, version):
    forge = version("lending-forge-version", "/bin/forge")
    solc = version("lending-solc-version", "/bin/solc")
    if not forge or "1.7.1" not in forge or not solc or "0.8.30" not in solc:
        return {"status": "blocked", "code": "lending_runtime_unavailable", "tools": []}
    tools = [foundry(invoke)]
    if tools[0]["status"] == "completed":
        path = Path("/scratch/lending-observations.json")
        path.write_text(json.dumps(tools[0]["observations"]), encoding="ascii")
        row = measured(invoke, "sympy-lending", ("/bin/python3.12", "-I", "-S", "-B",
                       "/lending_worker.py", str(path)), 6)
        if row["status"] == "completed":
            try:
                model = json.loads(row["stdout"])
                if (row["exit_code"] != 0 or model["version"] != "1.14.0"
                        or model["mismatch"] != [[4, "LND-001"], [6, "LND-002"]]
                        or not all(model[k] is True for k in ("initiation", "symbolic_preservation", "nonvacuity_observed"))):
                    raise ValueError
                row["model"] = model
            except (ValueError, KeyError, TypeError):
                row.update(status="failed", code="unexpected_lending_model")
        tools.append(row)
    else:
        tools.append({"tool": "sympy-lending", "status": "skipped", "code": "measurements_missing"})
    started = time.monotonic()
    from pashov_entry_points import entry_points
    entries = entry_points("/lending/src/LendingLedger.sol")
    available = len(entries) == 1 and entries[0][1].startswith("LendingLedger.accrue(")
    tools.append({"tool": "pashov-entry-points", "status": "completed" if available else "failed",
                  "wall_ms": round((time.monotonic() - started) * 1000),
                  "entries": [{"source": "fixtures/lending/LendingLedger.sol", "line": line, "header": text}
                              for line, text in entries]})
    # This optional binary qualification is version-only. It is not a security engine result.
    if Path("/bin/echidna").is_file():
        probe = measured(invoke, "echidna-version-probe", ("/bin/echidna", "--version", "+RTS", "-N1", "-RTS"), 2)
        detected = probe.get("stdout", "").strip()
        verified = probe["exit_code"] == 0 and "2.4.0" in detected
        probe.update(status="skipped" if verified else "unavailable",
                     version=detected if verified else None,
                     code="version_verified_campaign_not_configured" if verified else "version_probe_failed")
        tools.append(probe)
    good = all(tool["status"] == "completed" for tool in tools[:3])
    return {"status": "completed" if good else "failed",
            "code": "lending_controls_verified" if good else "lending_control_failed",
            "tools": tools, "versions": {"forge": forge, "solc": solc}}


if __name__ == "__main__":
    print(json.dumps(exact_model(json.loads(Path(sys.argv[1]).read_bytes())), sort_keys=True))
