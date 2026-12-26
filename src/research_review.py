"""Reconcile bounded historical slices with reviewed, attributed defensive requirements."""
from collections import Counter
import hashlib
import json
import re
from urllib.parse import urlsplit, urlunsplit

from foundation import Blocked, bounded_read, local_path
import spec_library


SOURCE = "research/defensive_review_batches.json"
EXTENSION = "research/defensive_review_batches-phase15.json"
PHASE16 = "research/defensive_review_batches-phase16.json"
PHASE17 = "research/defensive_review_batches-phase17.json"
PHASE18 = "research/defensive_review_batches-phase18.json"
PHASE19 = "research/defensive_review_batches-phase19.json"
ALLOWED_ARCHIVE = {"01_ALL_HACKS.md", "02_CASE_STUDIES.md", "05_AUDIT_FINDINGS.md", "07_METHOD_STATS.md"}
TOPICS = {
    "token-delivery": r"fee.on.transfer|rebas",
    "layout": r"storage layout|namespace|initializer",
    "liability": r"shortfall|liquidat|insolven|collateral",
    "oracle": r"price feed|oracle|grace period",
    "settlement": r"finality|retry|duplicate|escrow",
    "callback": r"checks-effects-interactions|callback|reentran",
    "backing": r"backing|collateral|reserve",
    "signature": r"signature|eip-712|nonce",
    "cooldown": r"vesting|cooldown",
    "fee-accrual": r"(?:accrue|share).{0,35}trading fees",
    "weighted-pricing": r"weighted pool prices.{0,80}balances",
    "voting": r"timelock|quorum",
    "insurance": r"funding rate|insurance fund",
    "redeem": r"depeg|redemption",
    "borrow-policy": r"collateral factor|borrow index",
    "emergency": r"emergency pause|guardian",
    "rounding": r"overflow|rounding",
    "floor-policy": r"round(?:s|ed)? down|share.{0,35}floor",
    "governance-timing": r"proposal.{0,55}(?:expir|timelock|cancel)",
}
PATTERNS = {key: re.compile(value, re.IGNORECASE) for key, value in TOPICS.items()}


def canonical(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.netloc != parts.hostname:
        raise Blocked
    return urlunsplit(("https", parts.hostname, parts.path.rstrip("/"), "", ""))


def rows(root, archive, file):
    if file not in ALLOWED_ARCHIVE or file not in archive:
        raise Blocked
    pin = archive[file]
    raw = bounded_read(local_path(root, "research/historical/" + file), 5 * 1024 * 1024)
    if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise Blocked
    return raw.decode("utf-8-sig", errors="replace").splitlines()


def review(root, selected=None, *, phase15=False, phase16=False, phase17=False, phase18=False, phase19=False):
    archive = json.loads(bounded_read(local_path(root, "research/historical_intake.json"), 16384))
    pins = {row["file"]: row for row in archive["records"]}
    batches = json.loads(bounded_read(local_path(root, SOURCE), 65536))["batches"]
    if phase15 or phase16 or phase17 or phase18 or phase19:
        batches += json.loads(bounded_read(local_path(root, EXTENSION), 65536))["batches"]
    if phase16 or phase17 or phase18 or phase19:
        batches += json.loads(bounded_read(local_path(root, PHASE16), 65536))["batches"]
    if phase17 or phase18 or phase19:
        batches += json.loads(bounded_read(local_path(root, PHASE17), 65536))["batches"]
    if phase18 or phase19:
        batches += json.loads(bounded_read(local_path(root, PHASE18), 65536))["batches"]
    if phase19:
        batches += json.loads(bounded_read(local_path(root, PHASE19), 65536))["batches"]
    if len({item["id"] for item in batches}) != len(batches) or (selected and selected not in
                                                               {item["id"] for item in batches}):
        raise Blocked
    load_catalog = (spec_library.latest if phase19 else spec_library.sixth if phase18 else spec_library.fifth if phase17 else spec_library.fourth if phase16
                    else spec_library.current if phase15 else spec_library.extended)
    catalog = load_catalog(root)
    requirements = {item["id"]: item for item in catalog["requirements"]}
    from_files = {}
    examined = {}
    groups = {}
    measured = []
    claims = 0
    for batch in batches:
        if selected and batch["id"] != selected:
            continue
        file, first, last = batch["source"], batch["first_line"], batch["last_line"]
        if file not in from_files:
            from_files[file] = rows(root, pins, file)
        document = from_files[file]
        if not (1 <= first <= last <= len(document) and last - first < 700):
            raise Blocked
        examined.setdefault(file, set()).update(range(first, last + 1))
        paragraph_headings = sum(line.startswith(("# ", "## ", "### ", "#### ")) for line in document[first-1:last])
        touched = Counter()
        patterns = {key: value for key, value in PATTERNS.items()
                    if (phase19 or key != "weighted-pricing") and (phase18 or phase19 or key != "fee-accrual") and
                    (phase16 or phase17 or phase18 or phase19 or key not in {"floor-policy", "governance-timing"})}
        for line in document[first-1:last]:
            touched.update(topic for topic, pattern in patterns.items() if pattern.search(line))
        measured.append({"id": batch["id"], "source": file, "sha256": pins[file]["sha256"], "first_line": first,
                         "last_line": last, "headings": paragraph_headings,
                         "topic_hits": dict(touched), "reviewed_claim_anchors": len(batch["claims"])})
        for claim in batch["claims"]:
            line = claim["line"]
            if not first <= line <= last or not PATTERNS[claim["topic"]].search(document[line - 1]):
                raise Blocked
            entry = requirements[claim["requirement"]]
            primary = canonical(entry["provenance"])
            confidence = claim["confidence"]
            if confidence not in {"primary_standard", "primary_documentation", "unresolved_application"}:
                raise Blocked
            key = (entry["id"], primary)
            card = groups.setdefault(key, {
                "requirement": entry["id"], "title": entry["title"], "module": entry["module"],
                "taxonomy": entry["taxonomy"], "primary": entry["provenance"],
                "confidence": confidence, "assumption": entry["assumptions"],
                "remediation_and_verification": entry["expected"], "limitations": entry["limitations"],
                "archive_claim_status": "incident_attribution_unadjudicated", "anchors": [],
            })
            if card["confidence"] != confidence:
                raise Blocked
            anchor = {"source": file, "line": line, "sha256": pins[file]["sha256"]}
            if anchor not in card["anchors"]:
                card["anchors"].append(anchor)
            claims += 1
    per_file = [{"source": file, "reviewed_slice_lines": len(numbers), "total_lines": len(from_files[file])}
                for file, numbers in examined.items()]
    covered = {item["module"] for item in groups.values()}
    return {"schema": 1, "network": False, "mode": "bounded_defensive_reconciliation",
            "batches": measured, "files_read_for_integrity": len(from_files), "processing_by_file": per_file,
            "lines_screened": sum(len(numbers) for numbers in examined.values()),
            "eligible_lines_in_examined_sources": sum(len(document) for document in from_files.values()),
            "distinct_taxonomy_families": sorted({family for row in groups.values() for family in row["taxonomy"]}),
            "review_confidence_counts": dict(Counter(row["confidence"] for row in groups.values())),
            "reviewed_claim_anchors": claims, "distinct_defensive_claims": len(groups),
            "duplicate_claim_anchors_collapsed": claims - len(groups),
            "incident_claims_confirmed": 0, "blind_benchmark_input": False,
            "modules_without_reconciled_claim": sorted({row["module"] for row in requirements.values()} - covered),
            "claims": list(groups.values())}
