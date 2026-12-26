"""Independently grade the pinned finite liquidity sensitivity run."""
from fractions import Fraction
from hashlib import sha256
import json
from math import isclose

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields


REQUIREMENT = "multivariate-liquidity-stress"
JOB = "3a4be060195343f3bc11eb617056bd92"
EVIDENCE = "410a7ce34b630d597dfc16d67c81ecbb2f70e5a8bcbf61870836385dacabac98"
INPUT = "ae874f1f394e117288a45d1b86dd7f8cac5ba0ff5aaa62b4b1acf111e2846830"
LABEL_FILE = "tests/labels/p25-salib.json"
LABEL_PIN = "29b669930c0ed27e52e9b2d90c8c886948e05dea05fe4081eaa7b77d3e77549d"
LIMIT = ("Abstract sensitivity for three independent equiprobable binary inputs, eight shortfall outcomes "
         "and twelve neighboring comparisons. Correlated inputs and implementation behavior are outside this model.")


def comparisons(observed, labels):
    model = observed["model"]
    checks = {
        "scenario-shortfalls": model["scenarios"] == labels["scenario_order"],
        "ordered-scenario-pairs": model["pairs"] == labels["pairs"],
        "all-monotone-neighbors": model["monotone_controls"] == model["monotone_matched"] == labels["edges"],
        "first-order-ranking": model["ranking"] == labels["first_order_ranking"],
        "zero-shortfall-scenario": model["smallest_shortfall"] == min(labels["scenario_order"]) == 0,
        "positive-shortfall-scenario": model["largest_shortfall"] == max(labels["scenario_order"]) == 60,
    }
    by_factor = {row["factor"]: row for row in observed["checks"]}
    if len(by_factor) != len(observed["checks"]) or by_factor.keys() != labels["ratios"].keys():
        raise Blocked("sensitivity_factor_mismatch")
    for factor, ratios in labels["ratios"].items():
        row = by_factor[factor]
        for kind, expected in zip(("first", "total"), ratios, strict=True):
            checks[f"{factor}-{kind}-order"] = (row["matched"] is True
                and row["property"] == "I25-MULTIVARIATE-LIQUIDITY"
                and row[f"exact_{kind}"] == expected
                and type(row[kind]) is float and isclose(row[kind], Fraction(expected), rel_tol=0, abs_tol=1e-12))
    return checks


def review(root, read_job):
    raw = bounded_read(local_path(root, LABEL_FILE), 4096)
    if sha256(raw).hexdigest() != LABEL_PIN:
        raise Blocked("sensitivity_label_digest_mismatch")
    labels = json.loads(raw, object_pairs_hook=unique_fields)
    report = read_job(JOB)
    scope = report["scope"]
    if (labels["schema"] != 1 or report["id"] != JOB or report["status"] != "completed"
            or report["artifact_verified"] is not True or report["evidence_hash"] != EVIDENCE
            or scope["project"] != "p25-liquidity-sensitivity" or scope["type"] != "model_suite"
            or scope["network"] is not False or scope["engines"] != ["salib"]
            or scope["verification_input_sha256"] != {"fixtures/salib-liquidity/liq-sensitivity.json": INPUT}):
        raise Blocked("sensitivity_scope_or_evidence_mismatch")
    tool, = (row for row in report["artifact"]["observation"]["tools"] if row["tool"] == "salib")
    if tool["status"] != "completed" or tool["specification_sha256"] != INPUT:
        raise Blocked("sensitivity_measurements_unavailable")
    checks = comparisons(tool, labels)
    if not all(checks.values()):
        raise Blocked("sensitivity_label_disagreement")
    return {"job": JOB, "sha256": EVIDENCE, "checks": list(checks), "limitations": LIMIT}
