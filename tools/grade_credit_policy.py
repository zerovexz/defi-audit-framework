"""Replay the two approved credit-policy evidence exports against independent scenario labels."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import scenario_disposition
from credit_policy_sequence import LABELS

LABEL_PIN = '2d6623e053b145ddf1fbb9617453ee65a7becb9aff441808b86ea37eecab2b1f'

CASES = {
    "boundary": ("Collateral boundary for the first debt.", ["pledged-loan-bound", "first-loan"]),
    "budget": ("Illustrative separate exposure budget of 50 units.", ["observed-budget-fifty"]),
    "guard": ("A debt-conditioned obligation without a designated scope witness.", ["debt-conditioned-withdrawal"]),
    "omissions": ("An independent custodian observation is required.", ["external-custodian-observation"]),
    "scope": ("Debt-conditioned withdrawal when the measured debt is zero.", ["debt-conditioned-withdrawal"]),
    "stale-repay": ("Repayment and reserve settlement remain available with a stale quote.",
                   ["stale-repayment-first-debt", "stale-repayment-reserve"]),
    "verified-scope-control": ("Independent observation for the zero-debt scope.",
                              ["debt-free-scope-witness"]),
}


def save(path, document):
    data = encoded(document)
    put(ROOT / path, data)
    return path, sha256(data).hexdigest()


def grade(package, approval):
    result_path = f"runs/integrated-assessments/{approval}/result.json"
    result_bytes = (ROOT / result_path).read_bytes()
    result = json.loads(result_bytes)
    binding = result["workflow"]["assertion_plan"]
    requirement = "collateral-transition-health"
    obligations = {name: {"requirement": requirement, "scope": scope, "roles": {"measured": checks}}
                   for name, (scope, checks) in CASES.items()}
    assessed = sorted({check for name, (_, checks) in CASES.items() if name != "omissions" for check in checks})
    location = f"specifications/coverage/{package}-scenarios"
    policy = save(location + ".scope.json", {"schema": 1, "assertion_plan": binding,
                                            "zero_witnesses": {"scope": "debt-free-scope-witness"}})
    contract = save(location + ".contract.json", {"schema": 1, "assertion_plan": binding,
                                                   "obligations": obligations})
    profile = save(location + ".json", {"schema": 1, "assertion_plan": binding,
                  "description": "Observation roles in the sealed credit-policy implementation trace.",
                  "obligations": {"observed-credit": {"requirement": requirement,
                    "scope": "Local credit-policy roles with approved scalar runtime evidence.",
                    "roles": {"measured": assessed}}}})
    audit = scenario_disposition.review(ROOT, *policy, *contract, *profile,
                                        result_path, sha256(result_bytes).hexdigest())
    raw_labels = (ROOT / LABELS).read_bytes()
    if sha256(raw_labels).hexdigest() != LABEL_PIN:
        raise Blocked("credit_scenario_labels_changed")
    expected = json.loads(raw_labels)["review"]
    measured = {case: audit["obligations"][case]["verdict"] for case in expected}
    path, pin = save(f"research/breadth-assurance/{package}-scenario-grade.json",
                     {**audit, "frozen_labels": {"path": LABELS, "sha256": LABEL_PIN},
                      "expectations": expected, "verdicts": measured, "matched": measured == expected})
    if measured != expected:
        raise Blocked("credit_scenario_grade_difference")
    return {"path": path, "sha256": pin, "verdicts": measured}


if __name__ == "__main__":
    print(json.dumps(grade(*sys.argv[1:]), sort_keys=True))
