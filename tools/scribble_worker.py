"""Instrument the fixed annotation controls and run them inside the existing jail."""
import hashlib
import json
from pathlib import Path
import shutil

from amm_worker import measured


NODE = "/bin/node"
COMPILER = "/bin/solc-0.8.29"
FORGE = "/bin/forge"
CLI = "/packages/scribble/node_modules/eth-scribble/dist/bin/scribble.js"
EXPECTED = ("test_CorrectSpecification()", "test_IncorrectSpecificationRejected()")


def execute(invoke):
    if not all(Path(path).is_file() for path in (NODE, COMPILER, FORGE, CLI)):
        return {"tool": "scribble", "status": "unavailable", "code": "optional_runtime_missing"}
    target = Path("/scratch/scribble")
    sources, tests = target / "src", target / "test"
    sources.mkdir(parents=True)
    tests.mkdir()
    # Scribble's metadata mapper treats a .sol output path as an original source.
    generated = target / "Instrumented.txt"
    metadata = target / "instrumentation.json"
    instrumentation = measured(invoke, "scribble-instrument", (
        NODE, "--jitless", "--no-warnings", "--max-old-space-size=96", CLI,
        "--compiler-version", "0.8.29", "--compiler-kind", "native", "--output-mode", "flat",
        "--instrumentation-metadata-file", str(metadata),
        "--output", str(generated), "/models/ScribbleReserve.sol"), 6)
    result = {"tool": "scribble", "version": "0.7.10 / native Solc 0.8.29", "status": "failed",
              "code": "instrumentation_incomplete", "outcomes": [instrumentation], "timeout_seconds": 6}
    if instrumentation["status"] != "completed" or instrumentation["exit_code"] != 0 or not generated.is_file():
        return dict(result, status="timed_out") if instrumentation["status"] == "timed_out" else result
    contents = generated.read_bytes()
    if not 1 <= len(contents) <= 32768 or not metadata.is_file() or (
            b"AssertionFailed" not in contents and b"assert(" not in contents):
        return dict(result, code="generated_source_unexpected")
    (sources / "Reserve.sol").write_bytes(contents)
    shutil.copyfile("/models/ScribbleObserve.t.sol", tests / "Observe.t.sol")
    (target / "foundry.toml").write_text(
        '[profile.default]\nsrc="src"\ntest="test"\noffline=true\nffi=false\nfs_permissions=[]\nlibs=[]\nevm_version="cancun"\n',
        encoding="ascii")
    replay = measured(invoke, "scribble-forge", (FORGE, "test", "--root", str(target), "--offline", "--use", COMPILER,
                                                 "--out", str(target / "out"), "--cache-path", str(target / "cache"),
                                                 "--threads", "1", "--json"), 6)
    result["outcomes"].append(replay)
    rows = (instrumentation, replay)
    result.update(wall_ms=sum(row["wall_ms"] for row in rows), child_cpu_ms=sum(row["child_cpu_ms"] for row in rows),
                  cumulative_child_peak_kib=max(row["cumulative_child_peak_kib"] for row in rows),
                  generated_sha256=hashlib.sha256(contents).hexdigest(),
                  metadata_sha256=hashlib.sha256(metadata.read_bytes()).hexdigest())
    if replay["status"] == "timed_out":
        return dict(result, status="timed_out", code="instrumented_execution_timed_out")
    try:
        sources = json.loads(replay["stdout"])
        unit, = sources.values()
        observed = unit["test_results"]
        if set(observed) != set(EXPECTED) or replay["exit_code"] != 0:
            raise ValueError
        result["checks"] = [{"property": "E15-INSTRUMENTED-IDENTITY", "control": name,
                             "matched": observed[name]["status"] == "Success"} for name in EXPECTED]
        if all(row["matched"] for row in result["checks"]):
            result.update(status="completed", code="instrumented_controls_verified")
        else:
            result["code"] = "instrumented_controls_failed"
    except (ValueError, KeyError, TypeError):
        result["code"] = "instrumented_execution_incomplete"
    return result
