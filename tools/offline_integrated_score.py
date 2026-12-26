"""Grade retained integrated educational predictions against the frozen private labels."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
from advanced_acceptances import binding
from foundation import Blocked
from integrated_evaluation import load_family

FAMILIES = ("weighted", "range", "perp")
BASE = ROOT / "research/integrated-assessment-v1"
VERDICTS = {"clean", "defect", "abstain"}


def score_family(family):
    directory = BASE / "families" / family
    public, _ = load_family(family)
    freeze = json.loads((directory / "freeze.json").read_bytes())
    private = json.loads((directory / "private-labels.json").read_bytes())["labels"]
    pairs = {item["id"]: item["expected"] for item in private}
    declared = {item["id"] for item in public["cases"]}
    if (freeze["frozen_before_evaluation"] is not True or declared != pairs.keys()
            or len(declared) != len(private) or len(declared) != len(public["cases"])
            or not set(pairs.values()) <= VERDICTS):
        raise Blocked("offline_evaluation_label_set_changed")

    counts = Counter()
    bindings = []
    for case in public["cases"]:
        ident = case["id"]
        extension = {"Solidity": "sol", "Rust": "rs", "Move": "move", "Cairo": "cairo"}[case["language"]]
        source = ROOT / f"assessments/integrated-{ident}/contracts/Book.{extension}"
        if source.read_bytes() != case["source"].encode():
            raise Blocked("offline_evaluation_source_changed")
        path = BASE / "cases" / ident / "result.json"
        if not path.is_file():
            counts["unrun"] += 1
            continue
        result = json.loads(path.read_bytes())
        prediction = result["prediction"]
        evidence = result["evidence"]
        if (result["id"] != ident or result["family"] != family or prediction not in VERDICTS
                or result.get("repair") or not evidence
                or any(binding(row["path"]) != row for row in evidence)):
            raise Blocked("offline_evaluation_prediction_binding_changed")
        if "assessment" in result and binding(result["assessment"]["path"]) != result["assessment"]:
            raise Blocked("offline_evaluation_assessment_changed")
        expected = pairs[ident]
        counts[f"{expected}_as_{prediction}"] += 1
        counts["correct"] += int(expected == prediction)
        bindings.append(binding(path.relative_to(ROOT).as_posix()))
    return {"family": family, "cases": len(declared), "counts": dict(counts),
            "prediction_evidence": bindings,
            "author_dispatch_status": freeze.get("author_dispatch_status", "not_reported"),
            "freeze": binding((directory / "freeze.json").relative_to(ROOT).as_posix())}


def main():
    rows = [score_family(family) for family in FAMILIES]
    counts = Counter()
    for row in rows:
        counts.update(row["counts"])
    true_positives = counts["defect_as_defect"]
    judged = set(VERDICTS)
    flagged = sum(counts[f"{label}_as_defect"] for label in judged)
    defects = sum(counts[f"defect_as_{label}"] for label in judged)
    abstentions = sum(counts[f"abstain_as_{label}"] for label in judged)
    total = sum(row["cases"] for row in rows)
    print(json.dumps({
        "scope": "retained deterministic predictions, offline grading only",
        "cases": total, "scored": total - counts["unrun"], "correct": counts["correct"],
        "source_defect_recall": [true_positives, defects], "precision": [true_positives, flagged],
        "clean_false_positives": counts["clean_as_defect"],
        "required_abstention": [counts["abstain_as_abstain"], abstentions],
        "counts": dict(counts), "families": rows,
        "ai_arms": "pending", "label_custody": "separate held files accessible to project lead",
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
