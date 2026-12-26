"""Versioned defensive requirements, independently of any package recorder."""
import hashlib
from collections import Counter
import json
import re

from foundation import Blocked, bounded_read, local_path


SOURCE = "specifications/defensive-requirements-v1.json"
PIN = "c99b91466f888b7fdfc830c5655171d0c2d63987dc73ae8cc09aebdae46e45f4"
EXTENDED_SOURCE = "specifications/defensive-requirements-v2.json"
EXTENDED_PIN = "5424fadcff4ba49d35a6971d76111e8a8593f969f2368c95bfe59e9f1c3374a0"
CURRENT_SOURCE = "specifications/defensive-requirements-v3.json"
CURRENT_PIN = "5d45909373b5c71a28ecea58992c856e2bcd82dec35e34bd0f442f2901534339"
PHASE16_SOURCE = "specifications/defensive-requirements-v4.json"
PHASE16_PIN = "ef2f708e833efd93db4ae39fc76efd513951ed67d6d69f5c29e06652bc111217"
PHASE17_SOURCE = "specifications/defensive-requirements-v5.json"
PHASE17_PIN = "bb4d3fd9665bf2cf357c9cf9d09985010f44b7b9031aa1aab3aae490744b2867"
PHASE18_SOURCE = "specifications/defensive-requirements-v6.json"
PHASE18_PIN = "565dfd25deed689df896b07224fa2639738e07f7a7be259fe9c2b827f533fcf9"
LATEST_SOURCE = "specifications/defensive-requirements-v7.json"
LATEST_PIN = "7e377d2e94916606a484029cb4d754464aa8f7135e55f03131ed493b1812fa5c"


def catalog(root):
    raw = bounded_read(local_path(root, SOURCE), 65536)
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise Blocked
    return json.loads(raw)


def extended(root):
    raw = bounded_read(local_path(root, EXTENDED_SOURCE), 65536)
    if hashlib.sha256(raw).hexdigest() != EXTENDED_PIN:
        raise Blocked
    data = json.loads(raw)
    legacy = catalog(root)
    profiles = {row["id"]: row for row in data["prior"]}
    requirements = [dict(row, **{key: value for key, value in profiles[row["id"]].items() if key != "id"},
                         languages={"P": ["Go", "Rust"], "Q": ["Circom"]}.get(profiles[row["id"]]["module"], ["Solidity"]))
                    for row in legacy["requirements"]] + data["new_requirements"]
    support = Counter(row["support"] for row in requirements)
    return {"schema": data["schema"], "version": data["version"], "parent": legacy["version"],
            "sha256": EXTENDED_PIN, "requirements": requirements, "support_counts": dict(support),
            "basis": "reviewed_scope_history; property claims require evidence from a particular run"}


def current(root):
    raw = bounded_read(local_path(root, CURRENT_SOURCE), 65536)
    if hashlib.sha256(raw).hexdigest() != CURRENT_PIN:
        raise Blocked
    revision = json.loads(raw)
    prior = extended(root)
    additions = revision["category_additions"]
    requirements = [dict(row, categories=[*row["categories"], *additions.get(row["id"], [])])
                    for row in prior["requirements"]] + revision["new_requirements"]
    if len({row["id"] for row in requirements}) != len(requirements):
        raise Blocked
    counts = Counter(item["support"] for item in requirements)
    return {"schema": revision["schema"], "version": revision["version"], "parent": prior["version"],
            "sha256": CURRENT_PIN, "requirements": requirements, "support_counts": dict(counts),
            "basis": "catalog_scope_history; requirement-coverage rechecks current evidence anchors"}


def fourth(root):
    raw = bounded_read(local_path(root, PHASE16_SOURCE), 65536)
    if hashlib.sha256(raw).hexdigest() != PHASE16_PIN:
        raise Blocked
    revision = json.loads(raw)
    prior = current(root)
    limits = revision["limitation_updates"]
    requirements = [dict(row, limitations=limits.get(row["id"], row["limitations"]))
                    for row in prior["requirements"]] + revision["new_requirements"]
    if len({row["id"] for row in requirements}) != len(requirements):
        raise Blocked
    counts = Counter(row["support"] for row in requirements)
    return {**prior, "schema": revision["schema"], "version": revision["version"], "parent": prior["version"],
            "sha256": PHASE16_PIN, "requirements": requirements, "support_counts": dict(counts)}


def updated(root, source, pin, prior):
    raw = bounded_read(local_path(root, source), 65536)
    if hashlib.sha256(raw).hexdigest() != pin:
        raise Blocked
    revision = json.loads(raw)
    changes = revision["updates"]
    requirements = [dict(row, **changes.get(row["id"], {})) for row in prior["requirements"]]
    requirements.extend(revision["new_requirements"])
    if len({row["id"] for row in requirements}) != len(requirements):
        raise Blocked
    counts = Counter(row["support"] for row in requirements)
    return {**prior, "schema": revision["schema"], "version": revision["version"], "parent": prior["version"],
            "sha256": pin, "requirements": requirements, "support_counts": dict(counts)}


def fifth(root):
    return updated(root, PHASE17_SOURCE, PHASE17_PIN, fourth(root))


def sixth(root):
    return updated(root, PHASE18_SOURCE, PHASE18_PIN, fifth(root))


def latest(root):
    return updated(root, LATEST_SOURCE, LATEST_PIN, sixth(root))


def binding(root, category, specification):
    """Resolve explicit bindings only. A matching category is a review suggestion."""
    schema = specification["schema"]
    data = {2: catalog, 3: extended, 4: current, 5: fourth, 6: fifth, 7: sixth, 8: latest, 9: latest}[schema](root)
    records = {row["id"]: row for row in data["requirements"]}
    applications = {}
    for row in specification["checks"]:
        requirement = row.get("requirement")
        if requirement is None:
            continue
        entry = records.get(requirement)
        if (entry is None or category not in entry["categories"]
                or "forge" not in entry["engines"] or not re.fullmatch(r"[a-z0-9-]+", requirement)):
            raise Blocked
        applications[row["property"]] = requirement
    return {"version": data["version"], "sha256": data.get("sha256", PIN),
            "applications": applications}
