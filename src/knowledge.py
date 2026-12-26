"""Metadata-only retrieval over a small, locally curated source registry."""
from collections import Counter
from datetime import date
import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from foundation import Blocked, bounded_read, local_path


def tokens(value):
    return set(re.findall(r"[a-z0-9]+", value.lower()))


def canonical_url(value):
    url = urlsplit(value)
    if (url.scheme != "https" or not url.hostname or url.username or url.password or url.port not in (443, None)):
        raise Blocked
    kept = [(key, value) for key, value in parse_qsl(url.query, max_num_fields=16)
            if not key.casefold().startswith("utm_") and key.casefold() not in {"gclid", "fbclid"}]
    return urlunsplit(("https", url.hostname, url.path.rstrip("/") or "/", urlencode(sorted(kept)), ""))


def search(root, question, limit=3):
    if not isinstance(question, str) or not 1 <= len(question) <= 240 or not 1 <= limit <= 5:
        raise Blocked
    workspace = json.loads(bounded_read(local_path(root, "knowledge/index.json"), 65536))
    sources = workspace["records"]
    if workspace["schema"] != 1 or not 1 <= len(sources) <= 64:
        raise Blocked
    keys = tokens(question)
    curated = {}
    seen = set()
    for row in sources:
        ident = row["id"]
        url = canonical_url(row["url"])
        if (ident in seen or row["rights"] != "link_and_original_summary_only"
                or not all(isinstance(row[field], str) and row[field].strip() for field in
                           ("id", "publisher", "kind", "title", "note"))
                or not isinstance(row["topics"], list) or not 1 <= len(row["topics"]) <= 32
                or not all(isinstance(topic, str) and re.fullmatch(r"[a-z0-9]+", topic) for topic in row["topics"])):
            raise Blocked
        date.fromisoformat(row["reviewed"])
        if "defensive" in row:
            metadata = row["defensive"]
            if (not isinstance(metadata, dict) or set(metadata) != {"assumption", "requirement", "confidence"}
                    or metadata["confidence"] not in {"primary_standard", "primary_documentation"}
                    or not all(isinstance(value, str) and 1 <= len(value) <= 240 and value.isprintable()
                               for value in metadata.values())):
                raise Blocked
        seen.add(ident)
        prior = curated.get(url)
        if prior and (prior["publisher"], prior["kind"]) != (row["publisher"], row["kind"]):
            raise Blocked
        curated.setdefault(url, row)
    frequency = Counter(topic for row in curated.values() for topic in set(row["topics"]))
    ranked = []
    for url, row in curated.items():
        matches = keys.intersection(row["topics"])
        distinguishing = {topic for topic in matches if frequency[topic] == 1}
        if len(matches) >= 2 and (distinguishing or len(matches) >= 3):
            ranked.append(dict(row, matches=sorted(matches), score=len(matches) * 2 + len(distinguishing),
                                canonical_url=url, evidence_kind=(row['kind'] if row['kind'] in
                                    ('primary_standard','primary_documentation') else 'historical_context'),
                                implementation_validation='not_established_by_retrieval'))
    ranked.sort(key=lambda result: (-result["score"], result["id"]))
    ambiguous = (len(ranked) >= 2 and ranked[0]["score"] == ranked[1]["score"]
                 and len(set(ranked[0]["matches"]) ^ set(ranked[1]["matches"])) == 0)
    return {"status": "matched" if ranked else "no_supported_source", "records": ranked[:limit],
            "method": "weighted_curated_topics", "network": False,
            "duplicates_collapsed": len(sources) - len(curated),
            **({"status": "no_supported_source", "records": [], "reason": "ambiguous_match"} if ambiguous else {})}
