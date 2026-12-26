"""Index pinned public-source text and explain shared citations without merging incident records."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urldefrag, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from foundation import bounded_read, local_path
import defensive_knowledge

BASE = "research/advanced-program"
OVERLAP = "research/offline-handover/history-overlap.json"
INDEXES = {
    f"{BASE}/primary/index.json": "4329bfa55c2a20a3e8faee84ea7f5ec4705ac33df86a455e02cd1a4fc1871218",
    f"{BASE}/history/bulk/sources-a.json": "a0ca841c3ea91615e8dc6c4f0fe3ce59df68d1c25cd189105df2be0a996050cf",
    f"{BASE}/history/bulk/sources-b.json": "3a23327cfe09db978dc9d41180155f0aab343d7b9ce57fa9adcec58f43f3fba3",
    f"{BASE}/history/bulk/harvests/0324c3d58a97623e4f384709930e7a8f10a3d9ccd63f33b366f1a720a96a25da.json":
        "0324c3d58a97623e4f384709930e7a8f10a3d9ccd63f33b366f1a720a96a25da",
    "research/integrated-assessment-v1/history/source-selection.json":
        "900d4f912771ed1ee1644ae16a510b4c6b201d5f696ae37c4a0b61cb13f6391b",
}
DISPOSITIONS = {
    ("hundred-2022", "hundred-2023"): ("separate_reported_occurrences",
        "A later technical report refers to an earlier Hundred occurrence. Keep the earlier date unresolved."),
    ("aquifer-date-unresolved", "k3-capital-date-unresolved", "tectonic-date-unresolved", "x100-date-unresolved"):
        ("unresolved_leads", "The shared Hylo article does not establish an incident identity for these leads."),
    ("ctc-chain-date-unresolved", "hydration-date-unresolved", "near-intents-date-unresolved"):
        ("multiple_reports_in_roundup", "The roundup discusses separate protocols and does not resolve dates."),
    ("uwu-oracle-2024", "uwu-withdrawal-2024", "velocore-2024"):
        ("multiple_reports_in_roundup", "The two UwU records have different dates. Velocore is separately named."),
    ("apechain-2026", "initia-date-unresolved", "liquid-network-date-unresolved"):
        ("main_report_and_secondary_references", "The ApeChain report is the primary subject of the article. Its comparisons remain secondary."),
    ("allbridge-solana-date-unresolved", "foxmarket-date-unresolved"):
        ("unresolved_cross_reference", "The article names another project as its main subject. It does not resolve the Allbridge lead or establish a duplicate."),
}


def check(path, digest, limit=1024 * 1024):
    data = bounded_read(local_path(ROOT, path), limit)
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"source binding changed: {path}")
    return data


def source_identity(url):
    clean = urldefrag(url).url
    parts = urlsplit(clean)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        raise ValueError("invalid retained source URL")
    return sha256(clean.encode()).hexdigest(), parts.hostname


def adjudicate():
    raw = check(OVERLAP, "51c9b007fc8a2b562bbecaa707a245971864c440ed5834da0f96337347344d45")
    _, originals, sources = defensive_knowledge.load(ROOT)
    records = {row["id"]: row for row in originals}
    result = []
    for group in json.loads(raw)["review_candidates"]:
        keys = tuple(sorted(group["incident_keys"]))
        disposition, rationale = DISPOSITIONS[keys]
        members = []
        publishers = set()
        for key in keys:
            row = records[key]
            urls = [sources[citation["source_id"]]["url"] for citation in row["citations"]]
            matching = {host for url in urls for digest, host in [source_identity(url)]
                        if digest == group["source_identity_sha256"]}
            if not matching:
                raise ValueError(f"shared source no longer bound to {key}")
            publishers.update(matching)
            members.append({"id": key, "date": row["incident_date"], "attribution": row["attribution"]})
        result.append({"shared_source_sha256": group["source_identity_sha256"], "publishers": sorted(publishers),
                       "members": members, "disposition": disposition, "reason": rationale})
    if len(result) != len(DISPOSITIONS):
        raise ValueError("overlap group count changed")
    return result


def inventory(topic, limit):
    wanted = set(re.findall(r"[a-z0-9]{2,40}", topic.casefold()))
    by_id, excluded = {}, Counter()
    by_url, by_content, by_host = defaultdict(set), defaultdict(set), Counter()
    for path, digest in INDEXES.items():
        document = json.loads(check(path, digest, 4 << 20))
        for row in document["sources"]:
            status = row.get("status", "retained" if "text" in row else "unknown")
            if status != "retained":
                excluded[status] += 1
                continue
            ident, text = row["id"], row["text"]
            if not re.fullmatch(r"[a-f0-9]{20}", ident) or text["path"] != f"{BASE}/primary/{ident}.txt":
                raise ValueError("invalid public-source text binding")
            final, host = source_identity(row["final_url"])
            fields = (final, host, text["path"], text["sha256"])
            if ident in by_id:
                if by_id[ident]["fields"] != fields:
                    raise ValueError(f"source ledgers disagree: {ident}")
                by_id[ident]["indexes"].append(path)
                continue
            raw = check(text["path"], text["sha256"])
            if len(raw) != text.get("bytes", len(raw)):
                raise ValueError(f"retained source size changed: {ident}")
            words = set(re.findall(r"[a-z0-9]{2,40}", raw.decode("utf-8").casefold()))
            by_id[ident] = {"fields": fields, "indexes": [path], "matches": len(wanted & words)}
            by_host[host] += 1
            by_url[final].add(ident)
            by_content[text["sha256"]].add(ident)
    matches = sorted(((-row["matches"], ident) for ident, row in by_id.items() if row["matches"]))
    result = []
    seen = set()
    for score, ident in matches:
        row = by_id[ident]
        final, host, path, digest = row["fields"]
        if final in seen or digest in seen:
            continue
        seen.update((final, digest))
        result.append({"id": ident, "publisher": host, "local_text": path, "text_sha256": digest,
                       "matched_terms": -score, "source_ledgers": row["indexes"],
                       "status": "unreviewed_public_source_candidate"})
        if len(result) == limit:
            break
    return {"verified_texts": len(by_id), "publishers": dict(by_host), "nonretained_rows": dict(excluded),
            "distinct_final_source_urls": len(by_url), "distinct_text_digests": len(by_content),
            "shared_final_urls": [sorted(ids) for ids in by_url.values() if len(ids) > 1],
            "shared_texts": [sorted(ids) for ids in by_content.values() if len(ids) > 1],
            "matches": result}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--topic", default="")
    parser.add_argument("--limit", type=int, default=8, choices=range(1, 21))
    args = parser.parse_args()
    if len(args.topic) > 180:
        parser.error("topic exceeds 180 characters")
    print(json.dumps({"schema": 1, "overlap_adjudications": adjudicate(), "source_pool": inventory(args.topic, args.limit),
                      "merged_incidents": 0, "promoted_incidents": 0, "inputs": INDEXES,
                      "limits": ["Source identity and keyword ranking are retrieval data.",
                                 "A report and a retained text digest do not establish incident truth."]},
                     indent=2, sort_keys=True))
