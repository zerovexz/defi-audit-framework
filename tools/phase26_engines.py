"""Record bounded formal, integer flow, and executable state-model evidence."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from amm_worker import measured


ENTRY = ("/bin/python3.12", "-I", "-S", "-B", "/phase26_entry.py")
FLOW_INPUT = Path("/models/reserve-flow.json")
QUINT_INPUT = Path("/models/settlement_gate.qnt")
QUINT_TESTS = {"partition": ("preservesCash", "separatesLifecycle"), "opposed": ("opposedAllPaid",)}


def summarize(tool, version, rows, checks, code):
    pending = next((row["status"] for row in rows if row["status"] != "completed"), None)
    return {"tool": tool, "version": version, "status": pending or ("completed" if checks else "failed"),
            "code": code, "checks": checks, "outcomes": rows,
            "wall_ms": sum(row["wall_ms"] for row in rows),
            "child_cpu_ms": sum(row["child_cpu_ms"] for row in rows),
            "cumulative_child_peak_kib": max(row["cumulative_child_peak_kib"] for row in rows),
            "timeout_seconds": sum(row["timeout_seconds"] for row in rows)}


def static_rust_policy(invoke):
    entry = Path("/clippy_policy.py")
    if not entry.is_file():
        return {"tool": "clippy", "status": "unavailable", "code": "optional_runtime_missing"}
    row = measured(invoke, "clippy", ("/bin/python3.12", "-I", "-S", "-B", str(entry), "measure"), 8)
    if row["status"] != "completed":
        return row
    try:
        if row["exit_code"] != 0:
            raise ValueError
        data = json.loads(row["stdout"])
        locations = {(item["source"], item["line"], item["rule"]) for item in data["findings"]}
        if len(locations) != len(data["findings"]):
            raise ValueError
        return dict(row, version=data["toolchain"]["cargo-clippy"], findings=data["findings"],
                    checks=[{"packages": data["packages"], "rule": data["rule"],
                             "fixture_manifest_sha256": data["fixture_manifest_sha256"], "locations": len(locations)}],
                    code="native_arithmetic_policy_measured")
    except (ValueError, KeyError, TypeError):
        return dict(row, status="failed", code="native_arithmetic_policy_unavailable")


def formal(invoke):
    binary = "/usr/bin/why3"
    if not Path(binary).is_file() or not Path("/bin/z3").is_file():
        return {"tool": "why3", "status": "unavailable", "code": "optional_runtime_missing"}
    rows, checks = [], []
    for case, source in {"correct": "ReserveLoop", "opposed": "ReserveOpposed"}.items():
        target = Path(f"/scratch/why3-{case}")
        target.mkdir()
        args = (binary, "prove", "-a", "split_vc", "-D", "/usr/share/why3/drivers/z3_471.drv",
                "-o", str(target), f"/models/{source}.mlw")
        translation = measured(invoke, f"why3-{case}", args, 4)
        rows.append(translation)
        goals = sorted(target.iterdir())
        if (translation.get("exit_code") != 0 or not 1 <= len(goals) <= 24
                or any(not item.is_file() or item.is_symlink() or item.stat().st_size > 65536 for item in goals)):
            continue
        obligations = []
        for i, query in enumerate(goals):
            result = measured(invoke, f"why3-{case}-{i}", ("/bin/z3", "-smt2", str(query)), 2)
            verdict = result.get("stdout", "").strip()
            rows.append(result)
            if result.get("exit_code") != 0 or verdict not in {"sat", "unsat"}:
                continue
            obligations.append({"query": query.name, "verdict": verdict,
                                "query_sha256": sha256(query.read_bytes()).hexdigest()})
        if len(obligations) == len(goals):
            checks.append({"case": case, "source": source, "obligations": obligations})
    outcomes = {check["case"]: [goal["verdict"] for goal in check["obligations"]] for check in checks}
    accepted = bool(outcomes.get("correct")) and set(outcomes["correct"]) == {"unsat"} and outcomes.get("opposed") == ["sat"]
    return summarize("why3", "Why3 1.6.0 / pinned Z3", rows, checks if accepted else [],
                     "deductive_controls_verified" if accepted else "deductive_controls_incomplete")


def exact_flow(spec, capacities):
    supply = spec["supply"]
    edges = spec["edges"]
    if (len(supply) != 4 or len(edges) != 4 or len(capacities) != 4
            or any(type(limit) is not int or not 0 <= limit <= 9 for limit in capacities)):
        raise ValueError("unsupported_flow_domain")
    optimum, minimizers = None, []
    for amounts in product(*(range(limit + 1) for limit in capacities)):
        balance = [0] * len(supply)
        for (start, end, cost), amount in zip(edges, amounts, strict=True):
            balance[start] += amount
            balance[end] -= amount
        if balance != supply:
            continue
        value = sum(edge[2] * amount for edge, amount in zip(edges, amounts, strict=True))
        if optimum is None or value < optimum:
            optimum, minimizers = value, []
        if value == optimum:
            minimizers.append(list(amounts))
    return optimum, minimizers


def flow(invoke):
    if not Path("/packages/ortools-flow/ortools").is_dir():
        return {"tool": "ortools", "status": "unavailable", "code": "optional_runtime_missing"}
    row = measured(invoke, "ortools", (*ENTRY, "flow"), 4)
    if row["status"] != "completed":
        return row
    try:
        if row["exit_code"] != 0:
            raise ValueError
        raw = FLOW_INPUT.read_bytes()
        spec = json.loads(raw)
        output = json.loads(row["stdout"])
        outcomes = output["outcomes"]
        if output["version"] != "9.15.6755" or spec["profiles"].keys() != outcomes.keys():
            raise ValueError
        checks = []
        for name, capacities in spec["profiles"].items():
            optimum, feasible = exact_flow(spec, capacities)
            actual = outcomes[name]
            matches = actual == {"status": "infeasible"} if optimum is None else (
                actual["status"] == "optimal" and type(actual["cost"]) is int and actual["cost"] == optimum
                and all(type(amount) is int for amount in actual["flow"]) and actual["flow"] in feasible)
            checks.append({"case": name, "observed": actual, "exact_optimum": optimum, "matched": matches})
        accepted = all(case["matched"] for case in checks)
        return dict(row, version=output["version"], checks=checks, specification_sha256=sha256(raw).hexdigest(),
                    status="completed" if accepted else "failed",
                    code="integer_flow_verified" if accepted else "integer_flow_reference_disagreement")
    except (ValueError, KeyError, TypeError, IndexError, OSError):
        return dict(row, status="failed", code="flow_measurements_unavailable")


def simulate(invoke):
    node = "/bin/node"
    cli = "/packages/quint/node_modules/@informalsystems/quint/dist/src/cli.js"
    if not Path(node).is_file() or not Path(cli).is_file():
        return {"tool": "quint", "status": "unavailable", "code": "optional_runtime_missing"}
    rows, checks = [], []
    for case, invariants in QUINT_TESTS.items():
        trace = Path(f"/scratch/{case}.itf.json")
        arguments = (node, cli, "run", str(QUINT_INPUT), "--backend=typescript", "--seed=42",
                     "--max-samples=12", "--max-steps=4", "--verbosity=2", "--out-itf", str(trace),
                     "--invariants", *invariants)
        row = measured(invoke, "quint-" + case, arguments, 5)
        rows.append(row)
        result = row.get("stdout", "")
        if row["status"] != "completed":
            continue
        if row["exit_code"] == 0 and "[ok] No violation found" in result:
            checks.append({"case": case, "verdict": "sampled_invariants_hold", "seed": 42, "samples": 12, "steps": 4})
        elif row["exit_code"] != 0 and "[violation]" in result and trace.is_file():
            try:
                states = json.loads(trace.read_bytes())["states"]
                end = states[-1]
                if not 2 <= len(states) <= 5 or end["available"] != {"#bigint": "0"}:
                    raise ValueError
                checks.append({"case": case, "verdict": "sampled_invariant_rejected", "seed": 42,
                               "states": len(states), "terminal": {name: end[name] for name in ("available", "pending", "settled")}})
            except (ValueError, KeyError, TypeError, IndexError, OSError):
                continue
    accepted = {case["case"]: case["verdict"] for case in checks} == {
        "partition": "sampled_invariants_hold", "opposed": "sampled_invariant_rejected"}
    return summarize("quint", "0.35.0 TypeScript simulator", rows, checks if accepted else [],
                     "sampled_settlement_controls_verified" if accepted else "sampled_settlement_controls_incomplete")
