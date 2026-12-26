"""Measure fixed named source mutations in a synthetic payout test suite."""
import hashlib
from itertools import product
import json
from pathlib import Path
import sys


TOOL = "payout-mutation"
VERSION = "1.0"
SOURCE = Path("/models/payout_reference.py")
SOURCE_PIN = "7f447668f11b2b0a8cfcc0d279479b64e0aac48c704f906063c9c6ed9f9626fd"
DOMAIN = {"min_budget": 0, "max_budget": 6, "min_claim": 0, "max_claim": 4, "claim_count": 3}
MUTATIONS = {
    "reverse-priority": ("for claim in range(len(demands)):", "for claim in reversed(range(len(demands))):"),
    "omit-last": ("for claim in range(len(demands)):", "for claim in range(len(demands) - 1):"),
    "skip-exact-payment": (
        "take = min(remaining, demands[claim])",
        "take = 0 if remaining == demands[claim] else min(remaining, demands[claim])",
    ),
    "equivalent-cap": (
        "take = min(remaining, demands[claim])",
        "take = demands[claim] if demands[claim] <= remaining else remaining",
    ),
}
ALLOWED_BUILTINS = {"len": len, "min": min, "range": range, "reversed": reversed, "tuple": tuple}


def source_variants(path):
    if path.is_symlink():
        raise ValueError("unexpected_payout_fixture_link")
    with path.open("rb") as stream:
        raw = stream.read(4097)
    if len(raw) > 4096 or hashlib.sha256(raw).hexdigest() != SOURCE_PIN:
        raise ValueError("unexpected_payout_fixture_digest")
    source = raw.decode("ascii")
    yield "original", source
    for name, (original, modified) in MUTATIONS.items():
        if source.count(original) != 1:
            raise ValueError("unexpected_mutation_site_count")
        yield name, source.replace(original, modified, 1)


def allocate_function(source):
    namespace = {"__builtins__": ALLOWED_BUILTINS}
    exec(compile(source, "approved_payout_reference.py", "exec", dont_inherit=True), namespace)
    return namespace["allocate"]


def exact_payout(budget, demands):
    # The paid amount for a claim is the overlap of its cumulative interval with [0, budget).
    endpoints = [min(budget, sum(demands[:count])) for count in range(len(demands) + 1)]
    payments = tuple(endpoints[i + 1] - endpoints[i] for i in range(len(demands)))
    return payments, budget - endpoints[-1]


def aggregate_holds(budget, demands, observed):
    payments, remaining = observed
    return (len(payments) == len(demands) and remaining >= 0
            and all(0 <= paid <= claim for paid, claim in zip(payments, demands, strict=True))
            and sum(payments) + remaining == budget
            and sum(payments) == min(budget, sum(demands)))


def readout(observed):
    payments, remaining = observed
    return {"payments": list(payments), "remaining": remaining}


def measure(path):
    budgets = range(DOMAIN["min_budget"], DOMAIN["max_budget"] + 1)
    claims = range(DOMAIN["min_claim"], DOMAIN["max_claim"] + 1)
    inputs = tuple((budget, demand) for budget in budgets
                   for demand in product(claims, repeat=DOMAIN["claim_count"]))
    checks = []
    for case, source in source_variants(path):
        allocate = allocate_function(source)
        aggregate_failures = 0
        mismatches = 0
        first = None
        for budget, demands in inputs:
            actual = allocate(budget, demands)
            expected = exact_payout(budget, demands)
            if not aggregate_holds(budget, demands, actual):
                aggregate_failures += 1
            if actual != expected:
                mismatches += 1
                if first is None:
                    first = {"budget": budget, "demands": list(demands),
                             "expected": readout(expected), "observed": readout(actual)}
        # One added regression for tied ordered claims disputing a scarce unit.
        priority_passed = allocate(1, (0, 1, 1)) == ((0, 1, 0), 0)
        checks.append({
            "case": case,
            "source_sha256": hashlib.sha256(source.encode("ascii")).hexdigest(),
            "aggregate_failures": aggregate_failures,
            "priority_passed": priority_passed,
            "exact_mismatches": mismatches,
            "first_divergence": first,
        })
    return {"schema": 1, "source_sha256": SOURCE_PIN, "domain": DOMAIN,
            "input_count": len(inputs), "checks": checks}


def execute(invoke):
    from amm_worker import measured

    row = measured(invoke, TOOL, ("/bin/python3.12", "-I", "-S", "-B", "/payout_mutation_worker.py"), 4)
    if row["status"] != "completed":
        return row
    try:
        if row["exit_code"] != 0:
            raise ValueError("mutation_program_failed")
        result = json.loads(row["stdout"])
        checks = result["checks"]
        if (result["schema"] != 1 or result["source_sha256"] != SOURCE_PIN
                or result["domain"] != DOMAIN or result["input_count"] != 875
                or [check["case"] for check in checks] != ["original", *MUTATIONS.keys()]):
            raise ValueError("unexpected_mutation_artifact")
        row.update(version=VERSION, checks=checks, source_sha256=SOURCE_PIN,
                   domain=DOMAIN, input_count=result["input_count"], code="payout_mutation_measured")
    except (ValueError, KeyError, TypeError):
        row.update(status="failed", code="invalid_payout_mutation_measurement")
    return row


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit(2)
    print(json.dumps(measure(SOURCE), sort_keys=True))
