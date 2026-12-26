"""Score verified evidence after the run against separately committed labels."""
import json
import re

from foundation import Blocked, bounded_read, local_path
from package_gate import sha256, unique_fields


def score(root, report, key, committed):
    if (re.fullmatch(r"[a-z][a-z0-9-]{0,39}", key) is None
            or re.fullmatch(r"[0-9a-f]{64}", committed) is None
            or report.get("artifact_verified") is not True):
        raise Blocked
    data = bounded_read(local_path(root, f"evaluation/{key}.json"), 16384)
    if sha256(data) != committed:
        raise Blocked
    labels = json.loads(data, object_pairs_hook=unique_fields)
    if (set(labels) != {"schema", "manifest_sha256", "labels"} or labels["schema"] != 1
            or labels["manifest_sha256"] != report["scope"]["manifest_sha256"]):
        raise Blocked
    review = report.get("evidence_review", {})
    observed = {row["property"]: row["verdict"] for row in review.get("observations", [])}
    expected = labels["labels"]
    if not isinstance(expected, dict) or set(observed) - set(expected) or not all(
            label in {"matched_control", "seeded_measurement_discrepancy"} for label in expected.values()):
        raise Blocked
    by_label = {label: {"planned": 0, "matches": 0, "mismatches": 0, "unassessed": 0}
                for label in ("matched_control", "seeded_measurement_discrepancy")}
    outcomes = {}
    for prop, label in expected.items():
        verdict = observed.get(prop)
        if verdict not in {"match", "mismatch", None}:
            raise Blocked
        group = by_label[label]
        group["planned"] += 1
        group[{"match": "matches", "mismatch": "mismatches", None: "unassessed"}[verdict]] += 1
        outcomes[prop] = {"label": label, "verdict": verdict or "unassessed"}
    normal = by_label["matched_control"]
    seeded = by_label["seeded_measurement_discrepancy"]
    tp, fp, missed = seeded["mismatches"], normal["mismatches"], seeded["matches"]
    engines = {row["engine"]: row for row in report.get("engine_results", [])}
    static = engines.get("slither", {})
    static_count = len(static.get("measurements", {}).get("warnings", []))
    return {"job": report["id"], "evidence_sha256": report["evidence_hash"], "key_sha256": committed,
            "adjudication": "bounded_reference_measurement",
            "verified_correct_rows": normal["matches"], "detected_seeded_discrepancies": tp,
            "false_positives": fp, "missed_seeded_discrepancies": missed,
            "unassessed": normal["unassessed"] + seeded["unassessed"],
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall_assessed_seeded_rows": tp / (tp + missed) if tp + missed else None,
            "recall_planned_seeded_rows": tp / seeded["planned"] if seeded["planned"] else None,
            "protocol_defect_recall": None, "rows": outcomes, "static_observations": static_count,
            "arms": {
                "foundry_capture": {"status": engines.get("forge", {}).get("status", "unavailable"),
                                    "observations": len(observed), "role": "measurements"},
                "foundry_and_reference": {"status": review.get("status", "unavailable"),
                                           "detected_seeded_discrepancies": tp, "false_positives": fp},
                "slither": {"status": static.get("status", "not_selected"), "unadjudicated_observations": static_count},
                "combined": {"detected_seeded_discrepancies": tp, "false_positives": fp,
                             "additional_unadjudicated_static_observations": static_count},
            }}
