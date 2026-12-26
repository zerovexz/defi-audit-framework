"""Additional fixed local engines for the existing Phase 11 model scheduler."""
from collections import deque
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import time

from amm_worker import measured
from r1cs_reference import check, decode, matches_conservation


ROOT = Path("/models")
SCRATCH = Path("/scratch")


def rust_native(invoke, catalog):
    executable = "/bin/native-ledger-rust"
    if not Path(executable).is_file():
        return {"tool": "rust-native", "status": "unavailable", "code": "optional_runtime_missing"}
    cases = [(spec["id"], case, spec[case]) for spec in catalog["specifications"] if spec["rule"] == "native"
             for case in ("corrected", "incorrect")]
    data = "\n".join(f"{item['before'][0]} {item['before'][1]} {item['amount']} {int(item['commit'])}"
                     for _, _, item in cases) + "\n"
    path = SCRATCH / "native-rust.txt"
    path.write_text(data, encoding="ascii")
    row = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=path),
                   "rust-native", (executable,), 3)
    row["version"] = "rustc 1.92.0 / x86_64-unknown-linux-musl"
    if row["status"] == "completed":
        try:
            observed = [[int(cell) for cell in line.split()] for line in row["stdout"].splitlines()]
            if len(observed) != len(cases) or row["exit_code"] != 0:
                raise ValueError
            checks = [{"property": prop, "control": case, "observed": value, "reference": item["observed"],
                       "matched": value == item["observed"]} for (prop, case, item), value in zip(cases, observed)]
            row["checks"] = checks
            if any(item["matched"] != (item["control"] == "corrected") for item in checks):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            row.update(status="failed", code="unexpected_rust_control")
    return row


def circuit(invoke, version):
    executable = "/bin/circom"
    if not Path(executable).is_file():
        return {"tool": "circom-r1cs", "status": "unavailable", "code": "optional_runtime_missing"}
    identity = version("phase12-circom-version", executable)
    if not identity or "2.2.3" not in identity:
        return {"tool": "circom-r1cs", "status": "unavailable", "code": "runtime_version_failed"}
    row = measured(invoke, "circom-r1cs", (executable, str(ROOT / "Conservation.circom"),
                   "--r1cs", "--sym", "--O0", "--output", str(SCRATCH)), 5)
    row["version"] = identity
    if row["status"] == "completed":
        try:
            if row["exit_code"]:
                raise ValueError
            raw = (SCRATCH / "Conservation.r1cs").read_bytes()
            sym = (SCRATCH / "Conservation.sym").read_bytes()
            if len(raw) > 4096 or len(sym) > 512:
                raise ValueError
            field, constraints = decode(raw)
            entries = [line.split(",") for line in sym.decode('ascii').splitlines()]
            symbols = {name: int(wire) for _, wire, _, name in entries}
            if len(entries) != 3 or symbols != {"main.total": 1, "main.left": 2, "main.right": 3}:
                raise ValueError
            witness = [1, 0, 0, 0]
            for name, value in (("main.total", 12), ("main.left", 7), ("main.right", 5)):
                witness[symbols[name]] = value
            witnesses = [
                ("valid_witness", witness, [12], True),
                ("wrong_public", witness, [13], False),
                ("wrong_equation", [1, 13, *witness[2:]], [13], False),
                ("zero_boundary", [1, 0, 0, 0], [0], True),
                ("field_wrap_is_not_integer_range_checked", [1, 0, field - 1, 1], [0], True),
            ]
            source = (ROOT / "Conservation.circom").read_bytes()
            source_digest = "81ad748fc74823c173e15e3d957140d3071eca91ec2f312f0958306f3f794ab2"
            source_matches = (len(source) <= 4096 and hashlib.sha256(source).hexdigest() == source_digest and
                              matches_conservation(field, constraints))
            row["checks"] = [{"property": "Q12-R1CS-CONSERVE", "control": label,
                              "valid": check(field, constraints, values, public), "expected": expected}
                             for label, values, public, expected in witnesses]
            row["checks"].append({"property": "Q28-CIRCUIT-SOURCE-EQUATION", "control": "polynomial_identity",
                                  "valid": source_matches, "expected": True})
            row.update(constraints=len(constraints), public_inputs=1, field="BN254 scalar field",
                       r1cs_sha256=hashlib.sha256(raw).hexdigest(), sym_sha256=hashlib.sha256(sym).hexdigest(),
                       r1cs_hex=raw.hex(), sym_hex=sym.hex(),
                       source_sha256=source_digest)
            if any(item["valid"] != item["expected"] for item in row["checks"]):
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError, struct.error):
            row.update(status="failed", code="unexpected_r1cs_control")
    return row


def explore():
    """Enumerate finite ideal source/destination transitions, independently of EVM."""
    start = time.monotonic()
    initial = (frozenset(), frozenset(), 0, 0, 0)
    pending = deque([initial])
    visited = {initial}
    amount = (7, 5)
    transitions = 0

    def admissible(deposited, finalized, next_receipt, escrow, supply):
        expected = set(range(next_receipt))
        return (finalized <= deposited and expected <= finalized and 0 <= supply <= escrow
                and escrow == sum(amount[index] for index in deposited)
                and supply == sum(amount[index] for index in expected))

    correct = True
    while pending:
        deposited, finalized, following, escrow, supply = pending.popleft()
        correct &= admissible(deposited, finalized, following, escrow, supply)
        for index in range(len(amount)):
            candidates = []
            if index not in deposited:
                candidates.append((deposited | {index}, finalized, following, escrow + amount[index], supply))
            if index in deposited and index not in finalized:
                candidates.append((deposited, finalized | {index}, following, escrow, supply))
            if index == following and index in finalized:
                candidates.append((deposited, finalized, following + 1, escrow, supply + amount[index]))
            for candidate in candidates:
                transitions += 1
                if candidate not in visited:
                    visited.add(candidate)
                    pending.append(candidate)
    invalid = admissible({0, 1}, {0, 1}, 2, 12, 14)
    final_reached = (frozenset({0, 1}), frozenset({0, 1}), 2, 12, 12) in visited
    return {"tool": "finite-state", "version": "bounded enumerator v1",
            "status": "completed" if correct and not invalid and final_reached else "failed",
            "wall_ms": round((time.monotonic() - start) * 1000, 3),
            "checks": [{"property": "O12-FINITE-CONSERVATION", "states": len(visited), "transitions": transitions,
                        "corrected": correct, "incorrect": invalid, "settled_reachable": final_reached,
                        "bound": "two receipts, exact deduplicated reachable states"}]}


def sensitivity():
    start = time.monotonic()
    if not Path("/packages/mpmath.whl").is_file():
        return {"tool": "mpmath-stress", "status": "unavailable", "code": "optional_runtime_missing"}
    sys.path.insert(0, "/packages/mpmath.whl")
    import mpmath

    outcomes = []
    with mpmath.workdps(50):
        for first_bps in (5_000, 7_000, 9_000):
            for second_bps in (5_000, 7_000, 9_000):
                for outflow in (25, 30, 35):
                    exact = Fraction(100 * first_bps + 50 * second_bps, 10_000)
                    approximate = (mpmath.mpf(100) * first_bps + mpmath.mpf(50) * second_bps) / 10_000
                    exact_margin = exact - 100
                    margin = approximate - 100
                    outcomes.append({"haircut_basis_points": [10_000 - first_bps, 10_000 - second_bps],
                                     "outflow": outflow, "solvent": exact >= 100, "liquid": outflow <= 30,
                                     "mark": str(exact), "independent_sign_match": mpmath.sign(margin) ==
                                     (int(exact_margin > 0) - int(exact_margin < 0))})
    matches = all(row["independent_sign_match"] for row in outcomes)
    return {"tool": "mpmath-stress", "version": mpmath.__version__, "status": "completed" if matches else "failed",
            "wall_ms": round((time.monotonic() - start) * 1000, 3),
            "checks": [{"property": "I12-GRID", "scenarios": len(outcomes),
                        "solvent": sum(row["solvent"] for row in outcomes),
                        "liquid": sum(row["liquid"] for row in outcomes), "precision_digits": 50,
                        "agreement": matches, "outcomes": outcomes}]}


def compiler_formal(invoke, version):
    solc = version("phase12-solc-formal-version", "/bin/solc")
    if not solc or not Path("/bin/z3").is_file():
        return {"tool": "smtchecker-z3", "status": "unavailable", "code": "compiler_or_solver_missing"}
    checks = []
    invocations = []
    started = time.monotonic()
    try:
        contents = (ROOT / "Assertions.sol").read_text(encoding="utf-8")
        for control, name, expected in (("corrected", "CorrectAccounting", "unsat"),
                                        ("incorrect", "IncorrectAccounting", "sat")):
            path = SCRATCH / (control + "-compile.json")
            request = {"language": "Solidity", "sources": {"Assertions.sol": {"content": contents}},
                       "settings": {"outputSelection": {"*": {"*": ["abi"]}},
                                    "modelChecker": {"engine": "bmc", "targets": ["assert"], "solvers": ["smtlib2"],
                                                     "contracts": {"Assertions.sol": [name]},
                                                     "timeout": 500, "showUnproved": True, "showProvedSafe": True}}}
            path.write_text(json.dumps(request), encoding="utf-8")
            first = measured(lambda tool, args, timeout: invoke(tool, args, timeout, input_path=path),
                             "smt-" + control + "-compile", ("/bin/solc", "--standard-json",
                                                             "--no-import-callback"), 3)
            invocations.append(first)
            if first["status"] != "completed" or first["exit_code"] != 0:
                checks.append({"control": control, "compiler": first})
                raise ValueError
            data = json.loads(first["stdout"])
            queries = data.get("auxiliaryInputRequested", {}).get("smtlib2queries", {})
            if not 1 <= len(queries) <= 6:
                checks.append({"control": control, "compiler_diagnostics": data.get("errors", [])})
                raise ValueError
            results = []
            for index, (query_id, script) in enumerate(queries.items(), 1):
                if len(script) > 65536:
                    raise ValueError
                query = SCRATCH / f"smt-{control}-{index}.smt2"
                query.write_text(script, encoding="utf-8")
                executed = measured(invoke, f"smt-{control}-{index}", ("/bin/z3", "-smt2", str(query)), 2)
                invocations.append(executed)
                verdict, diagnostic = solver_output(executed)
                results.append({"query": query_id, "verdict": verdict, "execution": executed["status"],
                                "exit_code": executed.get("exit_code"), "wall_ms": executed["wall_ms"],
                                "child_cpu_ms": executed["child_cpu_ms"], "diagnostic": diagnostic,
                                "stderr": executed.get("stderr", "")})
            checks.append({"property": "E12-COMPILER-ASSERT", "control": control, "expected": expected,
                           "compiler_wall_ms": first["wall_ms"], "queries": results})
            answers = [item["verdict"] for item in results if item["execution"] == "completed"]
            if len(answers) != len(results) or any(answer not in {"sat", "unsat"} for answer in answers):
                raise ValueError
            if (expected == "sat" and "sat" not in answers) or (expected == "unsat" and set(answers) != {"unsat"}):
                raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        return {"tool": "smtchecker-z3", "version": solc, "status": "failed",
                "code": "source_to_solver_control_incomplete", "checks": checks}
    return {"tool": "smtchecker-z3", "version": solc, "status": "completed", "checks": checks,
            "wall_ms": round((time.monotonic() - started) * 1000, 3),
            "child_cpu_ms": sum(item["child_cpu_ms"] for item in invocations),
            "cumulative_child_peak_kib": max(item["cumulative_child_peak_kib"] for item in invocations)}


def solver_output(execution):
    lines = execution.get("stdout", "").splitlines()
    if execution["status"] != "completed" or not lines:
        return "incomplete", None
    verdict = lines[0].strip()
    if execution["exit_code"] == 0:
        return verdict, None
    # Solc appends a value query for diagnostics, even if the assertion query is unsatisfiable.
    if (execution["exit_code"] == 1 and verdict == "unsat" and len(lines) == 2
            and not execution.get("stderr") and re.fullmatch(
                r'\(error "line \d+ column \d+: model is not available"\)', lines[1].strip())):
        return verdict, "diagnostic_query_has_no_model"
    return "incomplete", None
