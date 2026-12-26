"""Trusted worker entry point. This file runs inside the WSL jail."""
from fractions import Fraction
from contextlib import nullcontext
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time


CONTROLS = {
    "testFloorMatchesProperty()": ("floor", "VLT-001"),
    "testCeilingMatchesProperty()": ("ceiling", "VLT-001"),
    "testCeilingControlReturnsTwo()": ("ceiling", "control-value"),
    "testFloorConservesLedger()": ("floor", "VLT-002"),
    "testCeilingConservesLedger()": ("ceiling", "VLT-002"),
}
SHELL_ENV = {"HOME": "/scratch", "PATH": "/bin", "TMPDIR": "/scratch",
             "LANG": "C.UTF-8", "RAYON_NUM_THREADS": "1"}
CAP = 262144


def proc_isolated():
    proc = Path("/proc")
    if not proc.exists():
        return True
    identity = proc / "self/exe"
    if Path("/models/clippy.selected").is_file():
        # A pid-only mount is required by Cargo current_exe(). It exposes only this PID namespace.
        return (not proc.is_symlink() and not (proc / "sys").exists()
                and {entry.name for entry in proc.iterdir() if entry.name.isdecimal()} == {"1"}
                and os.readlink(identity) == "/bin/python3.12")
    return (Path("/models/staticcheck.selected").is_file()
            and proc.stat().st_dev == Path("/scratch").stat().st_dev
            and not proc.is_symlink() and not identity.parent.is_symlink()
            and sorted(item.name for item in proc.iterdir()) == ["self"]
            and sorted(item.name for item in identity.parent.iterdir()) == ["exe"]
            and identity.is_symlink() and os.readlink(identity) == "/bin/staticcheck"
            and not any(os.access(directory, os.W_OK) for directory in (proc, identity.parent)))


def containment(canary):
    with socket.socket() as sock:
        sock.settimeout(0.5)
        try:
            sock.connect(("192.0.2.1", 443))
            egress_denied = False
        except OSError as error:
            egress_denied = error.errno in (101, 113)
    fixture = Path("/fixture/src/Vault.sol")
    try:
        with fixture.open("r+b"):
            immutable = False
    except PermissionError:
        immutable = True
    scratch = Path("/scratch/canary")
    scratch.write_bytes(b"synthetic-worker-canary")
    return {
        "unprivileged_pid_namespace": os.getpid() == 1 and os.getuid() == os.getgid() == 65534,
        "no_inherited_environment": not os.environ,
        "host_paths_hidden": proc_isolated() and not any(Path(path).exists() for path in (canary, "/mnt", "/sys")),
        "immutable_input": immutable and fixture.is_file(),
        "scratch_writable": scratch.read_bytes() == b"synthetic-worker-canary",
        "egress_denied": egress_denied,
        "limits": resource.getrlimit(resource.RLIMIT_CPU) == (10, 10)
        and resource.getrlimit(resource.RLIMIT_AS) == (4294967296, 4294967296)
        and resource.getrlimit(resource.RLIMIT_FSIZE) == (CAP, CAP)
        and resource.getrlimit(resource.RLIMIT_NOFILE) == (64, 64),
    }


def invoke(name, args, seconds, *, input_path=None):
    out = Path("/scratch", name + ".stdout")
    err = Path("/scratch", name + ".stderr")
    record = {"tool": name, "timeout_seconds": seconds}
    try:
        source = input_path.open("rb") if input_path else nullcontext(subprocess.DEVNULL)
        with out.open("wb") as stdout, err.open("wb") as stderr, source as stdin:
            process = subprocess.run(args, cwd="/scratch", env=SHELL_ENV, stdin=stdin,
                                     stdout=stdout, stderr=stderr, timeout=seconds)
        record.update(exit_code=process.returncode, status="completed")
    except subprocess.TimeoutExpired:
        record.update(exit_code=None, status="timed_out")
    except OSError:
        record.update(exit_code=None, status="unavailable")
    for label, file in (("stdout", out), ("stderr", err)):
        if file.exists():
            record[label] = file.read_bytes()[:CAP].decode(errors="replace")
    return record


def version(name, binary):
    result = invoke(name, (binary, "--version"), 2)
    if result["exit_code"] == 0:
        return result["stdout"].strip()
    return None


def evm():
    record = invoke("forge", ("/bin/forge", "test", "--root", "/fixture", "--offline",
                              "--use", "/bin/solc", "--out", "/scratch/out",
                              "--cache-path", "/scratch/cache", "--threads", "1", "--json"), 8)
    record["tests"] = []
    if record["status"] != "completed":
        return record
    try:
        raw = json.loads(record.get("stdout", ""))
        rows = [suite["test_results"] for suite in raw.values() if "test_results" in suite]
        if len(rows) != 1 or set(rows[0]) != set(CONTROLS):
            raise ValueError
        tests = rows[0]
        for name, result in tests.items():
            control, property_id = CONTROLS[name]
            if result["status"] not in ("Success", "Failure"):
                raise ValueError
            record["tests"].append({"test": name, "control": control, "property": property_id,
                                    "outcome": "pass" if result["status"] == "Success" else "fail",
                                    "reason": result.get("reason")})
        if (record["exit_code"] == 0) != all(t["outcome"] == "pass" for t in record["tests"]):
            raise ValueError
        if record["exit_code"] not in (0, 1):
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError):
        record.update(status="failed", tests=[], code="compilation_or_output_error")
    return record


def static_analysis(target="/fixture/src/Vault.sol", *, bounded_hints=False):
    if not Path("/packages/slither").is_dir():
        return {"tool": "slither", "status": "unavailable", "code": "packages_missing"}
    sys.path.insert(0, "/packages")
    package_version = importlib.metadata.version("slither-analyzer")
    arguments = "--evm-version cancun --allow-paths /package" if bounded_hints else "--evm-version cancun"
    detector_subset = ("--detect", "unchecked-transfer,divide-before-multiply,timestamp") if bounded_hints else ()
    record = invoke("slither", ("/bin/python3.12", "-I", "-S", "-B", "-c",
                                "import sys; sys.path.insert(0,'/packages'); "
                                "from slither.__main__ import main; main()",
                                target, "--compile-force-framework", "solc",
                                "--solc", "/bin/solc", "--solc-args", arguments,
                                "--disallow-partial", "--json", "/scratch/slither.json",
                                "--fail-none", *detector_subset), 7)
    record["version"] = package_version
    if detector_subset:
        record["detector_scope"] = detector_subset[-1].split(",")
    if record["status"] != "completed":
        return record
    try:
        output = Path("/scratch/slither.json")
        with output.open("rb") as stream:
            data = stream.read(CAP + 1)
        if len(data) > CAP:
            raise ValueError
        raw = json.loads(data)
        if record["exit_code"] != 0 or raw["success"] is not True:
            raise ValueError
        record["warnings"] = [{"detector": item["check"], "impact": item["impact"],
                               "confidence": item["confidence"]}
                              for item in raw["results"].get("detectors", [])[:128]]
        if bounded_hints:
            for warning, item in zip(record["warnings"], raw["results"].get("detectors", [])):
                locations = []
                for element in item.get("elements", [])[:8]:
                    location = element.get("source_mapping", {})
                    path = location.get("filename_absolute", "")
                    if path.startswith("/package/"):
                        locations.append({"source": path.removeprefix("/package/"), "lines": location.get("lines", [])[:8]})
                warning.update(kind="unverified_static_observation", locations=locations)
        else:
            record["json"] = data.decode()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        record.update(status="failed", code="source_analysis_error")
    return record


def accounting(tests):
    exact = Fraction(2 * 2, 3)
    expected = exact.numerator // exact.denominator
    results = {row["test"]: row for row in tests}
    floor = results["testFloorMatchesProperty()"]
    wrong = results["testCeilingMatchesProperty()"]
    observed_two = results["testCeilingControlReturnsTwo()"]
    ledger_checks = [row for row in tests if row["property"] == "VLT-002"]
    matches = (
        expected == 1 and floor["outcome"] == "pass" and wrong["outcome"] == "fail"
        and wrong["reason"] == "floor property" and observed_two["outcome"] == "pass"
        and all(row["outcome"] == "pass" for row in ledger_checks)
    )
    return {
        "tool": "python-fraction", "version": sys.version.split()[0], "status": "completed",
        "control_expectations_met": matches,
        "checks": [
            {"property": "VLT-001", "control": "floor", "expected": expected,
             "observed": 1 if floor["outcome"] == "pass" else None, "outcome": floor["outcome"]},
            {"property": "VLT-001", "control": "ceiling", "expected": expected,
             "observed": 2 if observed_two["outcome"] == "pass" else None, "outcome": wrong["outcome"]},
            *({"property": "VLT-002", "control": row["control"], "assets_after": 5,
               "outcome": row["outcome"]} for row in ledger_checks),
        ],
        "exact_shares_before_rounding": str(exact),
    }


def compare_integer_model():
    z3 = version("z3-version", "/bin/z3")
    if not z3 or "4.15.4" not in z3:
        return {"tool": "z3-model-pilot", "status": "unavailable", "code": "z3_missing_or_mismatch"}
    # This is an abstract model with fixed synthetic constants and no Solidity input.
    expressions = {"floor": "(div (* 2 assets) 3)", "ceiling": "(div (+ (* 2 assets) 2) 3)"}
    checks = []
    for control, expression in expressions.items():
        spec = Path("/scratch", control + ".smt2")
        spec.write_text(
            "(set-logic QF_LIA)\n(set-option :timeout 1000)\n"
            "(declare-const assets Int)\n"
            "(assert (and (>= assets 0) (<= assets 100)))\n"
            f"(define-fun shares () Int {expression})\n"
            "(assert (not (and (<= (* 3 shares) (* 2 assets))"
            " (< (* 2 assets) (* 3 (+ shares 1))))))\n(check-sat)\n", encoding="ascii",
        )
        began = time.monotonic()
        result = invoke("z3-" + control, ("/bin/z3", "-smt2", str(spec)), 2)
        result["elapsed_ms"] = round((time.monotonic() - began) * 1000)
        result["solver_result"] = result.get("stdout", "").strip()
        result["control"] = control
        checks.append(result)
    weights = [Fraction(2 * assets, 3) for assets in range(101)]
    errors = {"floor": sum(not (int(value) <= value < int(value) + 1) for value in weights),
              "ceiling": sum(not (-(-value.numerator // value.denominator) <= value <
                                  -(-value.numerator // value.denominator) + 1) for value in weights)}
    solver_results = [(row["exit_code"], row["solver_result"]) for row in checks]
    matches = solver_results == [(0, "unsat"), (0, "sat")] and errors == {"floor": 0, "ceiling": 67}
    return {"tool": "z3-model-pilot", "status": "completed" if matches else "failed",
            "version": z3, "abstract_model_only": True, "scope": "integer quantities 0..100",
            "checks": checks, "fraction_exhaustive_mismatches": errors}


def main(mode, canary):
    checks = containment(canary)
    report = {"schema": 1, "containment": checks, "tools": []}
    if not all(checks.values()):
        return dict(report, status="blocked", code="containment_denied")
    if mode == "probe":
        return dict(report, status="completed", code="containment_verified")
    if mode == "delay":
        time.sleep(60)
        return dict(report, status="failed", code="timeout_control_failed")
    if mode == "model":
        model = compare_integer_model()
        report["tools"].append(model)
        if model["status"] == "unavailable":
            return dict(report, status="blocked", code="model_runtime_unavailable")
        if model["status"] != "completed":
            return dict(report, status="failed", code="model_comparison_failed")
        return dict(report, status="completed", code="model_comparison_verified")
    if mode == "sequence":
        sys.path.insert(0, "/")
        from sequence_worker import compare
        return dict(report, **compare(invoke, version))
    if mode == "erc4626":
        sys.path.insert(0, "/")
        from erc_worker import execute
        return dict(report, **execute(invoke, version))
    if mode == "models":
        sys.path.insert(0, "/")
        from model_worker import execute
        return dict(report, **execute(invoke, version))
    if mode in ("lending", "amm", "engine-check", "package"):
        sys.path.insert(0, "/")
        if mode == "lending":
            from lending_worker import execute
        elif mode == "amm":
            from amm_worker import execute
        elif mode == "engine-check":
            from engine_worker import execute
        else:
            from package_worker import execute
            return dict(report, **execute(invoke, version, static_analysis))
        return dict(report, **execute(invoke, version))
    compiler = version("solc-version", "/bin/solc")
    forge = version("forge-version", "/bin/forge")
    report["versions"] = {"solc": compiler, "forge": forge, "python": sys.version.split()[0]}
    if not compiler or "0.8.30+commit.73712a01" not in compiler or not forge or "1.7.1" not in forge:
        return dict(report, status="blocked", code="tool_version_mismatch")
    dynamic = evm()
    report["tools"].append(dynamic)
    if dynamic["status"] != "completed":
        report["tools"].extend({"tool": name, "status": "skipped", "code": "evm_prerequisite"}
                               for name in ("slither", "python-fraction"))
        failure = "timed_out" if dynamic["status"] == "timed_out" else "failed"
        return dict(report, status=failure, code=dynamic.get("code", "evm_unavailable"))
    if mode == "invalid":
        return dict(report, status="failed", code="invalid_control_unexpectedly_built")
    model = accounting(dynamic["tests"])
    static = static_analysis()
    report["tools"].extend((model, static))
    if not model["control_expectations_met"]:
        return dict(report, status="failed", code="unexpected_property_result")
    if static["status"] not in ("completed", "unavailable"):
        return dict(report, status="failed", code="static_analysis_incomplete")
    return dict(report, status="completed", code="benchmark_controls_verified")


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1], sys.argv[2]), sort_keys=True))
