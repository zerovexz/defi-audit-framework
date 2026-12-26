"""Reconcile every original toolkit and repository ID against saved runtime evidence."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import re
import sys

TOOLS = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS), str(TOOLS.parent / "src")]
import assessment
import engine_results
from foundation import Blocked, ROOT, bounded_read, local_path
from phase2 import Queue
from platform_inventory import known_combinations, table
import tool_inventory


SOURCES = {
    "DeFi_Security_Toolkit.txt": "eefee923cba62c83f6b028e7d74ade066a299d2ec724ed3635c1524ca1daf01c",
    "DeFi_AI_Security_Repositories.txt": "80241f1a102cc54c6f1e98d969522979149fc828afa6fd1dc8f1d4d27d33861b",
    "defi-security-taxonomy.md": "dfc410326acd1ec94bf318bc44a4867a7e01646fec69ec96fd7dc4883725e391",
}
LEGACY = (
    (5, "a47ac343b07844b3a4a6890f77939c70", "bd7d621267e9a682c5763ce3cce813c484a9d4d82515bb92881dd03955f04582"),
    (6, "9dedf6873d114f79a22423480af27fee", "d1fd26fe4ff7072495bc6ec861dda075afa3cb4afd433db1e1d2eca2560ad0e0"),
    (7, "8c6627e00a33401c9fe1397ceecda08d", "900cc0e8f777cb00197949cf5f2ad94f9e1d98c8718cab2d401873c90896a549"),
    (8, "afdb472a55874335bf194dca59067eb6", "ca981fcd32da5d57170c145a0fa7c1a33ef07cfd6076285d5b1a81895ec2179a"),
)
OVERRIDES = {
    "15": ("Redundant wrapper", "SmartBugs orchestration overlaps engines already run directly."),
    "47": ("Installed, incompatible", "The pinned Dafny runtime failed CoreCLR initialization under existing limits."),
    "69": ("Prerequisites staged", "Verified SPIN and TCC downloads. Matching libc and Linux headers were recovered for the LiteSVM build. The SPIN compiler profile and independent temporal controls remain open."),
    "R7": ("Redundant wrapper", "MIESC orchestration overlaps existing tools. The prior methodology assessment is retained."),
    "R8": ("Redundant wrapper", "SmartBugs orchestration overlaps existing tools. The prior methodology assessment is retained."),
}


def read_source(root, file, pin):
    raw = bounded_read(local_path(root, file), 262144)
    if sha256(raw).hexdigest() != pin:
        raise Blocked("original_inventory_digest_changed")
    return raw.decode("utf-8-sig")


def legacy_status(read_queue):
    observed = {}
    for phase, job, pin in LEGACY:
        row = read_queue(job)
        if row["status"] != "completed" or row["artifact_verified"] is not True or row["evidence_hash"] != pin:
            raise Blocked("legacy_engine_artifact_mismatch")
        for tool in engine_results.normalized(row["artifact"]["observation"], pin):
            if tool["status"] == "completed":
                observed[tool["engine"]] = (phase, job)
    return observed


def disposition(entry, observed, legacy):
    identity = entry["id"]
    binding = entry["application_binding"]
    previous = entry["catalog_disposition"]
    note = previous.casefold()
    if identity in OVERRIDES:
        return OVERRIDES[identity]
    if binding == "reuses_adapter":
        return "Redundant adapter entry", f"Shares {entry['engine']} with its primary entry."
    if binding == "adapter":
        runtime = entry["engine"]
        if entry["status"] == "available" and runtime in observed:
            return "Operational", f"{runtime} · [verified export](../runs/exports/{observed[runtime]}.json)"
        if entry["status"] == "available" and runtime in legacy:
            phase, job = legacy[runtime]
            return "Operational, legacy profile", f"{runtime} · verified job `{job}` · [Phase {phase}](PHASE{phase}_RESULTS.md)"
        if entry["status"] == "available":
            return "Integrated, no qualifying artifact", f"{runtime} · {previous}"
        return "Integrated, runtime incomplete", f"{runtime} · {', '.join(entry['missing_dependencies'])}"
    if binding == "component_only":
        return "Component integrated", entry["evidence"]
    if "duplicate source" in note:
        return "Redundant source entry", previous
    if "rejected" in note:
        return "Rejected", previous
    if "methodology only" in note or "reference only" in note:
        return "Reference only", previous
    if "not installed" in note or "planned" in note or "deferred" in note:
        return "Unimplemented", previous
    if "installed" in note or "downloaded" in note or "retrieved" in note:
        return "Local component, no app binding", previous
    return "Unimplemented", previous


def render(root, report, read_queue):
    source = {name: read_source(root, name, pin) for name, pin in SOURCES.items()}
    toolkit_ids = re.findall(r"^\[([0-9]{2,3})\]", source["DeFi_Security_Toolkit.txt"], re.M)
    inventory = tool_inventory.read(root)["entries"]
    if len(toolkit_ids) != 117 or set(toolkit_ids) != {entry["id"] for entry in inventory if not entry["id"].startswith("R")}:
        raise Blocked("toolkit_id_set_changed")
    repositories = source["DeFi_AI_Security_Repositories.txt"].casefold()
    for entry in inventory:
        if entry["id"].startswith("R") and entry["entry"].split(". ", 1)[0].casefold() not in repositories:
            raise Blocked("repository_source_mismatch")
    observed = {}
    known_combinations(root, report, observed)
    legacy = legacy_status(read_queue)
    rows = []
    counts = Counter()
    for entry in inventory:
        status, evidence = disposition(entry, observed, legacy)
        rows.append((entry["id"], entry["entry"], status, evidence))
        counts[status] += 1
    output = ["# Phase 26 original inventory reconciliation", "",
              "All 117 toolkit IDs and 52 repository IDs are tied to the original source files and compared with current runtime bindings.",
              "The execution column relies on archived results with matching queue and export digests, or individually pinned legacy queue evidence. Installed dependencies, shared wrappers, and methodology retain their own classifications.", "",
              *[f"- {status} — {counts[status]}" for status in sorted(counts)], "",
              *table(("ID", "Original entry", "Qualification state", "Evidence or disposition"), rows), "",
              "[Tool qualification](PHASE26_TOOL_DECISIONS.md) · [Platform inventory](PLATFORM_INVENTORY.md) · [Original toolkit](../DeFi_Security_Toolkit.txt) · [Original repositories](../DeFi_AI_Security_Repositories.txt)", ""]
    return "\n".join(output)


if __name__ == "__main__":
    queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
    with closing(queue.db):
        sys.stdout.buffer.write(render(ROOT, lambda job: assessment.report(queue, job), queue.report).encode("utf-8"))
