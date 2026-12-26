"""Check bounded financial specifications against separately stated identities."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import time

from amm_worker import measured


SYMBOL = re.compile(r"[a-z][a-z0-9_]{0,20}")
OPS = {"add": "+", "sub": "-", "mul": "*", "floor_div": "div"}
RELATIONS = {"equal": "=", "less_equal": "<=", "less": "<"}
SOLVERS = {"z3": ("-smt2",), "cvc5": ("--lang=smt2",)}


class DimensionError(ValueError):
    pass


def expression(node, units, depth=0):
    if depth > 12:
        raise ValueError("expression depth")
    if type(node) is int and 0 <= node <= 1_000_000:
        return "scalar", str(node)
    if isinstance(node, str) and node in units:
        return units[node], node
    if type(node) is not list or len(node) != 3 or node[0] not in OPS:
        raise ValueError("invalid expression")
    op, a, b = node
    first, left = expression(a, units, depth + 1)
    second, right = expression(b, units, depth + 1)
    if op in {"add", "sub"} and first != second:
        raise DimensionError("additive unit mismatch")
    if op in {"mul", "floor_div"} and (type(b) is not int or second != "scalar" or (op == "floor_div" and b == 0)):
        raise ValueError("requires admitted integer scale")
    return first, f"({OPS[op]} {left} {right})"


def predicate(item, units):
    relation, a, b = item
    first, left = expression(a, units)
    second, right = expression(b, units)
    if first != second:
        raise DimensionError("comparison unit mismatch")
    return f"({RELATIONS[relation]} {left} {right})"


def evaluate(node, values):
    if isinstance(node, str):
        return values[node]
    if isinstance(node, int):
        return Fraction(node)
    op, a, b = node
    left, right = evaluate(a, values), evaluate(b, values)
    if op == "add":
        return left + right
    if op == "sub":
        return left - right
    if op == "mul":
        return left * right
    return left // right


def holds(item, values):
    relation, a, b = item
    left, right = evaluate(a, values), evaluate(b, values)
    return {"equal": left == right, "less_equal": left <= right, "less": left < right}[relation]


def detailed_case(case):
    specs = case["inputs"]
    if not 1 <= len(specs) <= 12 or not 1 <= len(case["identities"]) <= 8 or len(case["domain"]) > 8:
        raise ValueError("invalid case size")
    units = {}
    values = {}
    declarations = []
    for symbol, row in specs.items():
        unit = row["unit"]
        if (not SYMBOL.fullmatch(symbol) or symbol == "result" or not SYMBOL.fullmatch(unit)
                or type(row["value"]) is not int or not 0 <= row["value"] <= 1_000_000):
            raise ValueError("invalid input")
        units[symbol] = unit
        values[symbol] = Fraction(row["value"])
        declarations.extend((f"(declare-const {symbol} Int)", f"(assert (<= 0 {symbol} 1000000))"))
        if row.get("fixed") is True:
            declarations.append(f"(assert (= {symbol} {row['value']}))")
    unit, body = expression(case["proposal"], units)
    if unit != case["result_unit"]:
        raise DimensionError("output unit mismatch")
    conditions = [predicate(rule, units) for rule in case["domain"]]
    units["result"] = unit
    identities = [predicate(rule, units) for rule in case["identities"]]
    values["result"] = Fraction(evaluate(case["proposal"], values))
    sample_in_domain = all(holds(rule, values) for rule in case["domain"])
    sample = all(holds(rule, values) for rule in case["identities"]) if sample_in_domain else None
    text = "\n".join(["(set-logic QF_LIA)", *declarations,
                      *(f"(assert {clause})" for clause in conditions),
                      f"(define-fun result () Int {body})"])
    return {"sample": sample, "sample_result": str(values["result"]), "unit": unit,
            "domain_query": text + "\n(check-sat)\n",
            "identity_query": text + "\n(assert (not (and " + " ".join(identities) + ")))\n(check-sat)\n"}


def run_solver(invoke, solver, case_index, phase, text):
    label = f"assurance-{solver}-{case_index}-{phase}"
    path = Path("/scratch", label + ".smt2")
    path.write_text(text, encoding="ascii")
    row = measured(invoke, label, ("/bin/" + solver, *SOLVERS[solver], str(path)), 2)
    result = row.get("stdout", "").strip()
    if row["status"] != "completed" or row["exit_code"] != 0 or result not in {"sat", "unsat"}:
        result = "incomplete"
    return {"solver": solver, "verdict": result, "status": row["status"],
            "wall_ms": row["wall_ms"], "child_cpu_ms": row["child_cpu_ms"],
            "cumulative_child_peak_kib": row["cumulative_child_peak_kib"]}


def combined(domains, identities, sample):
    if set(domains) == {"unsat"}:
        return "empty_domain"
    if set(domains) != {"sat"}:
        return "solver_disagreement" if set(domains) == {"sat", "unsat"} else "incomplete"
    if set(identities) == {"unsat"}:
        return "verified_identity" if sample is not False else "reference_disagreement"
    if set(identities) == {"sat"}:
        return "specification_contradiction"
    return "solver_disagreement" if set(identities) == {"sat", "unsat"} else "incomplete"


def execute(invoke, version):
    start = time.monotonic()
    versions = {solver: version("assurance-version-" + solver, "/bin/" + solver) for solver in SOLVERS}
    if not all(versions.values()):
        return {"tool": "spec-assurance", "status": "unavailable", "code": "required_solver_missing"}
    raw = Path("/models/assurance-v1.json").read_bytes()
    report = json.loads(raw)
    checks = []
    resources = []
    for number, case in enumerate(report["cases"], 1):
        check = {"property": case["property"], "control": case["control"], "expected": case["expected"],
                 "assumption": case["assumption"]}
        try:
            data = detailed_case(case)
            domain = [run_solver(invoke, solver, number, "domain", data["domain_query"]) for solver in SOLVERS]
            identity = ([run_solver(invoke, solver, number, "identity", data["identity_query"])
                         for solver in SOLVERS] if all(item["verdict"] == "sat" for item in domain) else [])
            resources.extend(domain + identity)
            status = combined([item["verdict"] for item in domain], [item["verdict"] for item in identity], data["sample"])
            check.update(verdict=status, sample_matches=data["sample"], sample_result=data["sample_result"],
                         unit=data["unit"], domain=domain, identity=identity)
        except DimensionError as error:
            check.update(verdict="dimension_error", diagnostic=str(error))
        except (ValueError, KeyError, TypeError):
            check.update(verdict="invalid_specification")
        check["matched"] = check["verdict"] == case["expected"]
        checks.append(check)
    completed = bool(checks) and all(row["matched"] for row in checks)
    return {"tool": "spec-assurance", "version": report["version"],
            "status": "completed" if completed else "failed",
            "code": "assurance_controls_verified" if completed else "assurance_incomplete",
            "specification_sha256": hashlib.sha256(raw).hexdigest(),
            "solver_versions": {name: text.splitlines()[0] for name, text in versions.items()}, "checks": checks,
            "wall_ms": round((time.monotonic() - start) * 1000, 3),
            "child_cpu_ms": sum(item["child_cpu_ms"] for item in resources),
            "cumulative_child_peak_kib": max((item["cumulative_child_peak_kib"] for item in resources), default=0),
            "timeout_seconds": 2}
