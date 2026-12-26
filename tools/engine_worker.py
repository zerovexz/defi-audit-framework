"""Isolated test-strength and symbolic accounting pilots on fixed local inputs."""
import hashlib
import json
from pathlib import Path
import shutil

from amm_worker import measured


PYTHON = ("/bin/python3.12", "-I", "-S", "-B")
FIXTURE = Path("/engine")


def fixture(name):
    root = Path("/scratch", name)
    for relative in ("src/Accounting.sol", "test/Accounting.t.sol", "foundry.toml"):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURE / relative, target)
    return root


def counterflow(invoke):
    results = []
    for label, effect, expected in (("corrected", "stake_add", "proved"),
                                    ("incorrect", "total_staked_add", "violated")):
        name = "counterflow-" + label
        path = Path("/scratch", name + ".json")
        path.write_text(json.dumps({
            "model": "staking_pool", "invariants": ["stake_integrity"],
            "init": ["all_zero"], "induction": {"k": 2},
            "functions": [{"name": "credit", "guards": ["amt_gt_0"], "effects": [effect]}],
        }), encoding="utf-8")
        row = measured(invoke, name, (*PYTHON, "/counterflow_entry.py", str(path)), 3)
        if row["status"] == "completed":
            try:
                data = json.loads(row["stdout"])
                if (row["exit_code"] != 0 or data["verdict"] != expected
                        or data["proof"] != {"kind": "k-induction", "k": 2, "init": ["all_zero"]}
                        or data["functions"] != [{"function": "credit", "vacuous": False}]):
                    raise ValueError
                row.update(outcome=expected, proof=data["proof"], model="abstract staking credit")
            except (ValueError, KeyError, TypeError):
                row.update(status="failed", code="unexpected_counterflow_result")
        results.append(row)
    return results


def halmos(invoke):
    root = fixture("halmos-project")
    output = Path("/scratch/halmos.json")
    row = measured(invoke, "halmos-symbolic", (*PYTHON, "-c",
                   "import os, sys; os.environ.update(FOUNDRY_THREADS='1', TOKIO_WORKER_THREADS='1'); "
                   "sys.path.insert(0,'/symbolic'); from halmos.__main__ import main; sys.exit(main())",
                   "--root", str(root), "--solver-command", "/bin/z3",
                   "--solver-timeout-branching", "500ms", "--solver-timeout-assertion", "1000ms",
                   "--solver-threads", "1", "--json-output", str(output), "--minimal-json-output"), 8)
    if row["status"] == "completed":
        try:
            data = json.loads(output.read_bytes())
            expected = {"check_Correct(uint8,uint8)": 0, "check_Control(uint8,uint8)": 1}
            groups, = data["test_results"].values()
            outcomes = {test["name"]: test["exitcode"] for test in groups}
            if row["exit_code"] != 1 or data["exitcode"] != 1 or outcomes != expected:
                raise ValueError
            row.update(controls=outcomes, model="pure arithmetic over two symbolic uint8 values")
        except (OSError, ValueError, KeyError, TypeError):
            row.update(status="failed", code="unexpected_halmos_result")
            if output.is_file():
                row["structured_output"] = output.read_text(encoding="utf-8")
    return row


def gambit(invoke):
    root = fixture("mutation-project")
    source = root / "src/Accounting.sol"

    def test(name):
        run = measured(invoke, name, ("/bin/forge", "test", "--root", str(root), "--offline", "--threads", "1",
                                     "--match-test", "test_Reconciles", "--json"), 2)
        outcome = run["status"]
        if outcome == "completed":
            try:
                suite, = json.loads(run["stdout"]).values()
                result = suite["test_results"]["test_Reconciles()"]
                outcome = {("Success", 0): "passed", ("Failure", 1): "failed"}.get(
                    (result["status"], run["exit_code"]), "unresolved")
            except (ValueError, KeyError, TypeError):
                outcome = "unresolved"
        return {"verdict": outcome, "wall_ms": run["wall_ms"], "child_cpu_ms": run["child_cpu_ms"],
                "cumulative_child_peak_kib": run["cumulative_child_peak_kib"]}

    baseline = test("mutation-baseline")
    if baseline["verdict"] != "passed":
        return {"tool": "gambit-mutation", "status": "failed", "code": "original_test_failed"}
    row = measured(invoke, "gambit-mutation", ("/bin/gambit", "mutate", "-f", str(source),
                   "--solc", "/bin/solc", "--mutations", "binary-op-mutation", "-n", "4", "-s", "129",
                   "-o", "/scratch/gambit"), 5)
    if row["status"] != "completed" or row["exit_code"] != 0:
        return dict(row, status="failed" if row["status"] == "completed" else row["status"],
                    code="gambit_invocation_failed")
    try:
        directory = Path("/scratch/gambit/mutants")
        paths = sorted(directory.rglob("Accounting.sol"))
        if len(paths) != 4:
            raise ValueError
        controls = []
        for index, path in enumerate(paths, start=1):
            data = path.read_bytes()
            source.write_bytes(data)
            outcome = test("gambit-control-" + str(index))
            verdict = outcome["verdict"]
            controls.append(dict(outcome, mutant=index, sha256=hashlib.sha256(data).hexdigest(),
                                 verdict={"failed": "killed", "passed": "survived"}.get(verdict, verdict)))
        row.update(controls=controls, candidate_count=len(paths), seed=129, baseline=baseline,
                   status="completed" if all(item["verdict"] in {"killed", "survived"} for item in controls)
                   else "failed")
    except (OSError, ValueError):
        row.update(status="failed", code="unexpected_gambit_result")
    return row


def execute(invoke, version):
    tools = []
    versions = {"forge": version("engine-forge-version", "/bin/forge"),
                "solc": version("engine-solc-version", "/bin/solc")}
    if Path("/counterflow/check.py").is_file() and Path("/symbolic/z3").is_dir():
        versions["counterflow"] = "14f0ba44c4d351ca3971d573e82c8d13ea981a47"
        versions["counterflow_z3_python"] = "4.12.6.0"
        tools.extend(counterflow(invoke))
    else:
        tools.append({"tool": "counterflow", "status": "unavailable", "code": "optional_runtime_missing"})
    if Path("/symbolic/halmos").is_dir() and Path("/bin/z3").is_file():
        versions["halmos"] = "0.3.3"
        versions["halmos_z3_executable"] = version("engine-z3-version", "/bin/z3")
        tools.append(halmos(invoke))
    else:
        tools.append({"tool": "halmos-symbolic", "status": "unavailable", "code": "optional_runtime_missing"})
    if Path("/bin/gambit").is_file():
        versions["gambit"] = "1.0.6 (verified release asset)"
        tools.append(gambit(invoke))
    else:
        tools.append({"tool": "gambit-mutation", "status": "unavailable", "code": "optional_runtime_missing"})
    completed = all(row["status"] == "completed" for row in tools)
    return {"status": "completed" if completed else "failed",
            "code": "engine_pilots_verified" if completed else "engine_pilots_incomplete",
            "tools": tools, "versions": versions}
