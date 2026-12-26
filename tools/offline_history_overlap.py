"""List exact shared source identities for incident reconciliation without merging records."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.parse import urldefrag

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import curated_history


def main():
    _, original, sources = curated_history.base.load(ROOT)
    _, supplemental = curated_history.load(ROOT)
    groups = defaultdict(lambda: defaultdict(set))
    for row in original:
        for cited in row["citations"]:
            url = urldefrag(sources[cited["source_id"]]["url"]).url
            groups[sha256(url.encode()).hexdigest()][row["id"]].add("base:" + row["id"])
    for row in supplemental:
        for cited in row["citations"]:
            url = urldefrag(cited["url"]).url
            groups[sha256(url.encode()).hexdigest()][row["incident_key"]].add(row["id"])
    overlaps = [
        {"source_identity_sha256": digest,
         "incident_keys": {key: sorted(records) for key, records in sorted(keys.items())}}
        for digest, keys in sorted(groups.items()) if len(keys) > 1
    ]
    print(json.dumps({"scope": "exact public source URL identity with fragment ignored",
                      "records": len(original) + len(supplemental), "source_identities": len(groups),
                      "cross_incident_key_groups": len(overlaps), "merged_incidents": 0,
                      "limits": ["One report can cover several incidents. A shared source is a review candidate."],
                      "review_candidates": overlaps}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
