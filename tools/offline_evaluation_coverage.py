"""Review frozen evaluation exercise coverage without executing educational contracts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from offline_integrated_score import BASE, score_family

PINS = {
    "range": ("n732", "16a3856e5d3b0aae106770bee8acefb01023154c78bcd7fff92e0b1df4ae51eb"),
    "perp": ("n769", "b7e51634d3b23a55d40d0940317881f35ec46bd9e727ab4eccc4f988b1cd90a1"),
}


def boundary_status(at_limit, beyond_limit):
    """Require a measured accepted boundary and a separately attributed limit rejection."""
    return "exercised" if at_limit and beyond_limit else "insufficient_evidence"


def review(family):
    ident, checksum = PINS[family]
    historical = score_family(family)
    result = json.loads((BASE / "cases" / ident / "result.json").read_bytes())
    directory = BASE / "families" / family
    labels = json.loads((directory / "private-labels.json").read_bytes())["labels"]
    label = next((row["expected"] for row in labels if row["id"] == ident), None)
    if label != "defect" or result["prediction"] != "clean":
        raise ValueError(f"disputed case labels changed: {ident}")
    raw = (directory / "reference.json").read_bytes()
    if sha256(raw).hexdigest() != checksum or result["full_state"]["status"] != "matched":
        raise ValueError(f"disputed case evidence changed: {ident}")
    full_state = result["full_state"]
    actions = json.loads(raw)["actions"]
    if len(actions) != full_state["actions"]:
        raise ValueError(f"reference length changed: {ident}")
    if family == "range":
        routes = [row for row in actions if row["arguments"][1] == 0]
        accepted = [row for row in routes if row["accepted"]]
        multi_band = at_limit = 0
        for row in accepted:
            _, _, stop, cap = row["arguments"]
            start = row["before"][0]
            m = 5 if stop > start else 4
            at_limit += row["before"][m] - row["after"][m] == cap
            multi_band += any(min(start, stop) < b < max(start, stop) for b in (4, 6))
        counts = {"route_observations": len(routes), "accepted_routes": len(accepted),
                  "accepted_multiband_routes": multi_band, "accepted_at_cumulative_limit": at_limit,
                  "unattributed_rejections": len(routes) - len(accepted)}
        coverage = boundary_status(at_limit, False)
        conclusion = ("The runtime returned complete frames. The retained controls did not establish the "
                      "cumulative budget boundary. Rejections are not separated by policy cause.")
    else:
        liquidations = [row for row in actions if row["arguments"][1] == 2]
        accepted = [row for row in liquidations if row["accepted"]]
        paid = sum(row["after"][13] > row["before"][13] for row in accepted)
        counts = {"liquidation_observations": len(liquidations), "accepted_liquidations": len(accepted),
                  "positive_keeper_credits": paid}
        coverage = "exercised" if paid else "insufficient_evidence"
        conclusion = ("The runtime returned complete frames. No accepted liquidation recorded a positive "
                      "keeper credit, so the trace could not assess its beneficiary.")
    return {"id": ident, "frozen_study": historical["freeze"], "reference_sha256": checksum,
            "original_prediction": result["prediction"], "original_expected": label,
            "snapshots": full_state["snapshots"], "field_comparisons": full_state["state_field_comparisons"],
            "coverage": coverage, "observed": counts, "reason": conclusion,
            "adjudication": "insufficient_test_coverage", "relabelled": False}


if __name__ == "__main__":
    print(json.dumps({"schema": 1, "scope": "read-only assessment of two frozen verdict disagreements",
                      "cases": [review(family) for family in PINS]}, indent=2, sort_keys=True))
