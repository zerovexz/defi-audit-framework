"""Isolated adapters for fixed synthetic model, solver, and native cases."""
from collections import deque
import json
from pathlib import Path
import sys
import time

from amm_worker import measured
from defensive_models import verify
import deep_models
import native_batch_worker
import native_parity
import nested_layout
import proof_worker
import proof_framing_worker
import receipt_worker
import receipt_restart_worker
import scribble_worker
import alloy_worker
import vyper_worker
import reference_proof_worker
import reserve_worker
import salib_worker
import phase26_engines
import geth_state_worker
import hevm_worker
import evmone_worker
import curve_fee_worker
import go_static_worker
import spec_assurance
import tlc_worker


ROOT = Path("/models")
SCRATCH = Path("/scratch")
SMT_PROGRAMS = {
    "N-CONSERVE": (
        "(declare-const x Int) (declare-const y Int) (declare-const a Int)"
        "(assert (and (>= x 0) (>= y 0) (>= a 0) (<= a x)))",
        "(assert (> a 0))",
        "(assert (not (= (+ (- x a) (+ y a)) (+ x y))))",
        "(assert (and (> a 0) (not (= (+ (- x a) y) (+ x y)))))",
    ),
    "O-SETTLE": (
        "(declare-const escrow Int) (declare-const supply Int) (declare-const a Int) (declare-const post Int)"
        "(assert (and (>= supply 0) (<= supply escrow) (> a 0) (= post (+ supply a))))",
        "(assert (<= (+ supply a) escrow))",
        "(assert (<= (+ supply a) escrow)) (assert (> post escrow))",
        "(assert (> post escrow))",
    ),
}


def prove(invoke, version, engine, modules):
    executable = "/bin/" + engine
    available = Path(executable).is_file()
    if not available:
        return {"tool": engine, "status": "unavailable", "code": "optional_runtime_missing"}
    identity = version("version-" + engine, executable)
    if not identity:
        return {"tool": engine, "status": "unavailable", "code": "runtime_version_failed"}
    results = []
    for prop, (pre, domain, corrected, incorrect) in SMT_PROGRAMS.items():
        if prop[0] not in modules:
            continue
        for control, query, expected in (("domain", domain, "sat"), ("corrected", corrected, "unsat"),
                                         ("incorrect", incorrect, "sat")):
            name = engine + "-" + prop + "-" + control
            path = SCRATCH / (name + ".smt2")
            path.write_text(f"(set-logic QF_LIA)\n{pre}\n{query}\n(check-sat)\n", encoding="ascii")
            options = ("--lang=smt2",) if engine == "cvc5" else ("-smt2",)
            row = measured(invoke, name, (executable, *options, str(path)), 2)
            result = row.get("stdout", "").strip()
            results.append({"property": prop, "control": control, "verdict": result,
                            "expected": expected, "wall_ms": row["wall_ms"], "child_cpu_ms": row["child_cpu_ms"],
                            "cumulative_child_peak_kib": row["cumulative_child_peak_kib"],
                            "status": ("completed" if row["status"] == "completed" and row["exit_code"] == 0
                                       and result == expected else "failed"),
                            "execution_status": row["status"]})
    return {"tool": engine, "version": identity.splitlines()[0], "checks": results,
            "wall_ms": sum(row["wall_ms"] for row in results),
            "child_cpu_ms": sum(row["child_cpu_ms"] for row in results),
            "cumulative_child_peak_kib": max(row["cumulative_child_peak_kib"] for row in results),
            "status": "completed" if all(row["status"] == "completed" for row in results) else "failed"}


def storage_layout(invoke, version):
    target = ROOT / "Layout.sol"
    compiler = version("layout-version", "/bin/solc")
    if not compiler or "0.8.30+commit.73712a01" not in compiler:
        return {"tool": "solc-layout", "status": "unavailable", "code": "compiler_not_qualified"}
    source = {"language": "Solidity", "sources": {"Layout.sol": {"content": target.read_text()}},
              "settings": {"outputSelection": {"*": {"*": ["storageLayout"]}}}}
    path = SCRATCH / "layout-input.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    row = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=path),
                   "solc-layout", ("/bin/solc", "--standard-json", "--no-import-callback"), 3)
    row["version"] = compiler
    if row["status"] == "completed":
        try:
            output = json.loads(row["stdout"])
            if row["exit_code"] or any(entry["severity"] == "error" for entry in output.get("errors", [])):
                raise ValueError
            contracts = output["contracts"]["Layout.sol"]
            layouts = {}
            for name in ("Baseline", "AppendOnly", "ChangedLayout"):
                layout = contracts[name]["storageLayout"]
                fields = []
                for field in layout["storage"]:
                    typ = layout["types"][field["type"]]
                    if set(typ) != {"encoding", "label", "numberOfBytes"} or typ["encoding"] != "inplace":
                        raise ValueError
                    fields.append([field["label"], field["slot"], field["offset"], typ["label"], typ["numberOfBytes"]])
                layouts[name] = fields
            base = layouts["Baseline"]
            allow = layouts["AppendOnly"][:len(base)] == base
            reject = layouts["ChangedLayout"][:len(base)] == base
            if not allow or reject:
                raise ValueError
            row.update(checks=[{"property": "C-LAYOUT", "corrected": allow, "incorrect": reject,
                                "layouts": layouts}])
        except (ValueError, KeyError, TypeError):
            row.update(status="failed", code="unexpected_layout_comparison")
    return row


def simulate_case(item):
    sys.path.insert(0, "/packages/simpy.whl")
    import simpy

    env = simpy.Environment()
    state = {"balance": item["initial"], "available": True, "pending": deque(), "paid": []}

    def apply(tick, kind, amount):
        yield env.timeout(tick)
        if kind == "withdraw":
            state["pending"].append(amount)
        elif kind == "fund":
            state["balance"] += amount
        else:
            state["available"] = kind == "recover"
        while state["available"] and state["pending"] and state["pending"][0] <= state["balance"]:
            value = state["pending"].popleft()
            state["balance"] -= value
            state["paid"].append([env.now, value])

    for event in item["events"]:
        env.process(apply(*event))
    env.run()
    return {"balance": state["balance"], "pending": list(state["pending"]), "paid": state["paid"]}


def simulate(catalog):
    if not Path("/packages/simpy.whl").is_file():
        return {"tool": "simpy-settlement", "status": "unavailable", "code": "optional_runtime_missing"}
    start = time.monotonic()
    checks = []
    for item in catalog["specifications"]:
        if item["rule"] != "settlement":
            continue
        corrected = simulate_case(item["corrected"])
        incorrect = simulate_case(item["incorrect"])
        checks.append({"property": item["id"], "corrected": corrected == item["corrected"]["observed"],
                       "incorrect": incorrect == item["incorrect"]["observed"], "simulation": corrected})
    status = "completed" if checks and all(row["corrected"] and not row["incorrect"] for row in checks) else "failed"
    return {"tool": "simpy-settlement", "version": "4.1.1", "status": status, "checks": checks,
            "wall_ms": round((time.monotonic() - start) * 1000)}


def native(invoke, catalog):
    if not Path("/bin/native-ledger-go").is_file():
        return {"tool": "go-native", "status": "unavailable", "code": "optional_runtime_missing"}
    specs = [item for item in catalog["specifications"] if item["rule"] == "native"]
    cases = [item[case] for item in specs for case in ("corrected", "incorrect")]
    data = [{key: item[key] for key in ("before", "amount", "commit")} for item in cases]
    path = SCRATCH / "go-input.json"
    path.write_text(json.dumps(data), encoding="ascii")
    row = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=path),
                   "go-native", ("/bin/native-ledger-go",), 3)
    row["version"] = "go1.27.2 synthetic accounting runtime"
    if row["status"] == "completed":
        try:
            observed = json.loads(row["stdout"])
            if len(observed) != len(cases) or row["exit_code"] != 0:
                raise ValueError
            row["checks"] = []
            for index, item in enumerate(specs):
                actual_a, actual_b = observed[index * 2:index * 2 + 2]
                matched = actual_a == cases[index * 2]["observed"]
                rejected = actual_b != cases[index * 2 + 1]["observed"]
                row["checks"].append({"property": item["id"], "corrected": matched, "incorrect": not rejected,
                                      "observations": [actual_a, actual_b]})
                if not matched or not rejected:
                    row.update(status="failed", code="native_control_mismatch")
        except (ValueError, KeyError, TypeError):
            row.update(status="failed", code="native_result_invalid")
    return row


def execute(invoke, version):
    catalog = json.loads((ROOT / "catalog.json").read_bytes())
    plan = json.loads((ROOT / "selection.json").read_bytes())
    modules = plan["modules"]
    engines = {
        "layout": lambda: storage_layout(invoke, version),
        "z3": lambda: prove(invoke, version, "z3", modules),
        "cvc5": lambda: prove(invoke, version, "cvc5", modules),
        "simpy": lambda: simulate(catalog),
        "go": lambda: native(invoke, catalog),
        "smtchecker": lambda: deep_models.compiler_formal(invoke, version),
        "stress": deep_models.sensitivity,
        "state-space": deep_models.explore,
        "rust": lambda: deep_models.rust_native(invoke, catalog),
        "circuit": lambda: deep_models.circuit(invoke, version),
        "tlc": lambda: tlc_worker.execute(invoke),
        "parity": lambda: native_parity.execute(invoke),
        "gnark": lambda: proof_worker.execute(invoke),
        "nested-layout": lambda: nested_layout.execute(invoke, version),
        "native-batch": lambda: native_batch_worker.execute(invoke),
        "native-admitted": lambda: native_batch_worker.execute_admitted(invoke),
        "receipt-replay": lambda: receipt_worker.execute(invoke),
        "receipt-restart": lambda: receipt_restart_worker.execute(invoke),
        "spec-assurance": lambda: spec_assurance.execute(invoke, version),
        "gnark-framing": lambda: proof_framing_worker.execute(invoke),
        "scribble": lambda: scribble_worker.execute(invoke),
        "alloy": lambda: alloy_worker.execute(invoke),
        "vyper": lambda: vyper_worker.execute(invoke),
        "vyper-admitted": lambda: vyper_worker.execute_admitted(invoke),
        "reference-proof": lambda: reference_proof_worker.execute(invoke),
        "scipy": lambda: reserve_worker.execute(invoke),
        "salib": lambda: salib_worker.execute(invoke),
        "hevm": lambda: hevm_worker.execute(invoke),
        "evmone": lambda: evmone_worker.execute(invoke),
        "curvesim": lambda: curve_fee_worker.execute(invoke),
        "staticcheck": lambda: go_static_worker.execute(invoke),
        "why3": lambda: phase26_engines.formal(invoke),
        "ortools": lambda: phase26_engines.flow(invoke),
        "quint": lambda: phase26_engines.simulate(invoke),
        "clippy": lambda: phase26_engines.static_rust_policy(invoke),
    }
    if "payout-mutation" in plan["engines"]:
        import payout_mutation_worker
        engines["payout-mutation"] = lambda: payout_mutation_worker.execute(invoke)
    if "mutmut" in plan["engines"]:
        import mutmut_worker
        engines["mutmut"] = lambda: mutmut_worker.execute(invoke)
    if "litesvm" in plan["engines"]:
        import litesvm_worker
        engines["litesvm"] = lambda: litesvm_worker.execute(invoke)
    start = time.monotonic()
    checks = verify(catalog, modules)
    tools = [{"tool": "fraction-models", "status": "completed" if all(item["expected"] for item in checks) else "failed",
              "checks": checks, "wall_ms": round((time.monotonic() - start) * 1000, 3)}]
    if not checks:
        tools[0].update(status="skipped", code="no_applicable_reference_checks")
    for name in plan["engines"]:
        if name == "circom-proof":
            import circom_proof_worker
            tools.append(circom_proof_worker.execute(invoke, tools[-1]))
        elif name == "geth-evm":
            interpreter, forge = geth_state_worker.execute(invoke)
            if forge is not None:
                tools.append(forge)
            tools.append(interpreter)
        else:
            tools.append(engines[name]())
    if "C" in modules and not {"layout", "nested-layout"}.intersection(plan["engines"]):
        tools.append({"tool": "solc-layout", "status": "skipped", "code": "engine_disabled_by_selection"})
    observed = {}
    for row in tools:
        if row["tool"] in {"z3", "cvc5"}:
            for check in row.get("checks", []):
                if check["verdict"] not in {"sat", "unsat"}:
                    continue
                key = check["property"] + "/" + check["control"]
                observed.setdefault(key, {})[row["tool"]] = check["verdict"]
    conflicts = [{"check": key, "verdicts": values} for key, values in observed.items()
                 if len(values) == 2 and len(set(values.values())) > 1]
    good = (all(item["status"] == "completed" or item.get("code") == "no_applicable_reference_checks"
                for item in tools) and not conflicts)
    return {"status": "completed" if good else "failed",
            "code": "model_suite_verified" if good else "model_suite_incomplete",
            "tools": tools, "model_selection": plan, "solver_disagreements": conflicts}
