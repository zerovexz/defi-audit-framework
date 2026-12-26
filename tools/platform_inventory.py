"""Render the exact local verification inventory and its recorded evidence status."""
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assessment
import engine_results
from foundation import Blocked, bounded_read, local_path
from phase2 import Queue
import requirement_coverage
import spec_library
import tool_inventory


EXPORT = re.compile(r"\.\./runs/exports/([a-f0-9]{32})\.json")
FIXTURE_DEPENDENCIES = {"openzeppelin-5.4.0.tgz": "Pinned source for the ERC-4626 comparison and composed AccessControl fixtures"}


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def table(headers, rows):
    yield "|" + "|".join(headers) + "|"
    yield "|" + "|".join("---" for _ in headers) + "|"
    for row in rows:
        yield "|" + "|".join(map(cell, row)) + "|"


def known_combinations(root, report, engine_evidence=None):
    documented = set()
    reports = [f"docs/PHASE{phase}_RESULTS.md" for phase in (*range(3, 21), 22, 23, 24, 25, 26)]
    reports.extend(("docs/ASTRA_HANDOVER_RESULTS.md", "docs/CONSTANT_PRODUCT_RESULTS.md",
                     "docs/ASTRA_MUTMUT_CIRCUIT_RESULTS.md", "docs/LITESVM_DEPENDENCY_QUALIFICATION.md",
                    "docs/CIRCOM_PROOF_RESULTS.md", "docs/CAPABILITY_BENCHMARK_RESULTS.md", "docs/PRODUCT_CYCLE1_RESULTS.md"))
    for report_path in reports:
        path = local_path(root, report_path)
        if path.is_file():
            documented.update(EXPORT.findall(bounded_read(path, 524288).decode("utf-8")))
    combos = {}
    audit = Counter()
    for job in sorted(documented):
        try:
            row = report(job)
            export = json.loads(bounded_read(local_path(root, f"runs/exports/{job}.json"), 4 * 1024 * 1024))
            observed_digest = hashlib.sha256(json.dumps(export["artifact"], sort_keys=True).encode("utf-8")).hexdigest()
            if (row.get("artifact_verified") is not True or export["id"] != job
                    or export["evidence_hash"] != row["evidence_hash"] or observed_digest != row["evidence_hash"]
                    or json.dumps(export["scope"], sort_keys=True) != json.dumps(row["scope"], sort_keys=True)
                    or export["status"] != row["status"]):
                raise Blocked
            def completed_tools(results):
                return tuple(sorted({item["tool"] for item in results if item["status"] == "completed"}))
            tools = completed_tools(row["engine_results"])
            stored = engine_results.normalized(export["artifact"]["observation"], observed_digest)
            if completed_tools(stored) != tools:
                raise Blocked
            if "engine_results" in export:
                if completed_tools(export["engine_results"]) != tools:
                    raise Blocked
            else:
                audit["legacy_reconstructed"] += 1
        except (Blocked, KeyError, ValueError, OSError, TypeError):
            audit["export_mismatch_or_missing"] += 1
            continue
        if row["status"] != "completed":
            audit["not_completed"] += 1
            continue
        audit["verified_completed"] += 1
        if engine_evidence is not None:
            for outcome in stored:
                if outcome["status"] == "completed":
                    engine_evidence.setdefault(outcome["engine"], job)
        if len(tools) > 1:
            combos.setdefault(tools, []).append(job)
    return combos, audit


def render(root, report):
    inventory = tool_inventory.read(root)
    registry = inventory["runtime_registry"]
    metrics = inventory["registry_summary"]
    methods = metrics["available_evaluation_methods"]
    coverage = requirement_coverage.report(root, report)
    catalog = spec_library.latest(root)
    verified, combination_audit = known_combinations(root, report)
    lines = ["# Platform inventory and coverage record", "",
             f"{metrics['available_runtimes']} available adapters, {len(methods)} distinct methods, "
             f"{coverage['with_executable_support']} original catalog obligations with bounded executable "
             f"evidence and {coverage['verified_anchors']} verified local anchors.", "",
             "The [defensive coverage record](DEFENSIVE_COVERAGE.md) includes open obligations beyond the original catalog. "
              "[Mutmut results](ASTRA_MUTMUT_CIRCUIT_RESULTS.md), [Circom proof results](CIRCOM_PROOF_RESULTS.md), "
               "[System Program qualification](LITESVM_DEPENDENCY_QUALIFICATION.md), and "
               "[capability/reward results](CAPABILITY_BENCHMARK_RESULTS.md) record the latest bounded checks. "
             "[Historical coverage snapshots](COVERAGE_MATRIX_HISTORY.md) preserve earlier wording.",
             "", "Original catalog coverage by evidence type: " + ", ".join(
                 f"{name} {value}" for name, value in sorted(coverage["support_counts"].items())) + ".",
             f"Historically reconciled: {coverage['historical_reconciled']}. "
             f"Partial requirements: {len(coverage['partially_supported'])}. "
             f"Unresolved artifact checks: {len(coverage['unresolved_anchors'])}.", "",
             "Implementation, abstract model, compiler control, R1CS constraint and cryptographic proof are "
             "separate evidence types. Compiler metadata and solver results do not imply deployed behavior. "
             "Installation, an AI opinion, and a passing infrastructure check do not advance a requirement.", "",
             "Availability records required files present. Individual reports identify what ran. "
             "The Phase 23 standalone reproducibility pilot remains available. Its source-policy logic is reused by "
             "the Phase 26 application adapter. [Phase 23 assurance](PHASE23_RESULTS.md)", "",
             "## Exact available method names", "",
             ", ".join(f"`{name}`" for name in methods), "",
             "## Adapter inventory and shared dependencies", ""]
    lines.extend(table(("Adapter", "Role", "Version pin", "Dependencies", "Shared components", "Boundary"),
        ((name, row["role"], row["pinned_version"] or row["compiler"] or "see run",
          ", ".join(row["dependencies"]) or "Python reference",
          ", ".join(row["shared_components"]) or "—", row["limitation"])
         for name, row in registry.items())))
    lines.extend(("", "## Runtime files outside the direct registry", ""))
    referenced = {name for row in registry.values() for name in row["dependencies"]}
    extras = sorted(path.name for path in local_path(root, "tools/vault-runtime").iterdir()
                    if path.is_file() and path.name not in referenced)
    lines.extend(table(("File", "Observed binding"),
                       ((name, FIXTURE_DEPENDENCIES.get(name, "Installed without a known execution binding"))
                        for name in extras)))
    unused = [name for name in extras if name not in FIXTURE_DEPENDENCIES]
    lines.extend(("", "Top-level runtime files without a known execution binding: "
                      + (", ".join(unused) if unused else "none") + ".",
                  "The runtime scan inventories top-level files. Bundled libraries and code paths have the scope of "
                  "the specific adapters that use them.", "",
                  "## Adopted framework and library components", ""))
    lines.extend(table(("Original inventory entry", "Actual use"),
                       ((row["entry"], row["evidence"]) for row in inventory["entries"]
                        if row["application_binding"] == "component_only")))
    lines.extend(("", "The Pashov entry-point helper and Counterflow solver component have active bounded paths "
                  "in the registry. Existing upstream runtime reuse includes the isolated Vyper wheels, Alloy/SAT4J, "
                  "hevm via shared Z3, evmone, Semgrep CE, SciPy/HiGHS, four CurveSim modules and Staticcheck with Go. "
                  "Six Nethereum proof-related data files are used through the local gnark-based verifier. "
                  "The full attribution and license records identify upstream pins and source files. "
                  "[Framework reuse](FRAMEWORK_REUSE.md) · [Notices](THIRD_PARTY_NOTICES.md)", "",
                  "OpenAudit, Trail of Bits Skills, and 0xSimao remain methodology references. SmartBugs and MIESC "
                  "remain wrapper references. The 52 original repository entries and 117-tool catalog retain their "
                  "individual dispositions. [Phase 26 entry reconciliation](PHASE26_INVENTORY.md) · [Historical dispositions](INTEGRATION_STATUS.md)", "",
                  "## Documented verified engine combinations", "",
                  f"{len(verified)} distinct combinations from {combination_audit['verified_completed']} completed "
                  "exports with matching queue artifacts and completed tool sets. "
                  f"{combination_audit['not_completed']} verified non-completed export(s) excluded. "
                  f"{combination_audit['export_mismatch_or_missing']} export(s) failed comparison. "
                  f"{combination_audit['legacy_reconstructed']} legacy export(s) used normalized tool results "
                  "reconstructed from their saved raw observations.", ""))
    lines.extend(table(("Completed tool outputs", "Verified runs", "Example"),
                       ((", ".join(tools), len(jobs), f"[saved export](../runs/exports/{jobs[0]}.json)")
                        for tools, jobs in sorted(verified.items()))))
    lines.extend(("", "## Exact security requirement evidence status", "",
                  "Every evidence link binds a saved job digest and one or more measured properties. "
                  "A partial entry has executable evidence for the stated subset and a documented gap. "
                  "It is excluded from the fully supported total. Multiple requirements can share a job or "
                  "observation. Such reuse does not create independent confirmations. "
                  "[Historical requirement-to-observation crosswalk](../specifications/requirement-evidence-v7.json)", ""))
    requirement_rows = []
    for row in sorted(catalog["requirements"], key=lambda item: (item["module"], item["id"])):
        entry = coverage["requirements"][row["id"]]
        anchor = entry.get("evidence")
        limit = row["limitations"]
        if anchor:
            label = anchor.get("property", f"{anchor['checks']} recorded checks")
            basis = f"[{label}](../runs/exports/{anchor['job']}.json)"
            if entry.get("prior_evidence"):
                prior = entry["prior_evidence"]
                basis += f" · [Earlier partial evidence](../runs/exports/{prior['job']}.json)"
            if anchor.get("scope"):
                limit = anchor["scope"] + " " + limit
            if anchor.get("gap"):
                limit = anchor["gap"] + " " + limit
        else:
            basis = entry["basis"]
        requirement_rows.append((row["module"], row["id"], row["title"], entry["status"], entry["support"], basis, limit))
    lines.extend(table(("Module", "Requirement", "Obligation", "Status", "Evidence type", "Evidence link", "Measured scope and limitations"),
                       requirement_rows))
    lines.extend(("", "## Taxonomy crosswalk", "",
                  "Counts describe requirements mapped to each DF identifier. Requirements may appear in more than one row. "
                  "A mapped check does not establish coverage of the entire taxonomy family. "
                  "[Supplied taxonomy](../defi-security-taxonomy.md)", ""))
    taxonomy = {}
    for item in catalog["requirements"]:
        entry = coverage["requirements"][item["id"]]
        for identifier in item["taxonomy"]:
            taxonomy.setdefault(identifier, Counter())[entry["status"]] += 1
    lines.extend(table(("Taxonomy identifier", "Verified", "Partial", "Unverified"),
                       ((identifier, statuses["verified"], statuses["partial"], statuses["unverified"])
                        for identifier, statuses in sorted(taxonomy.items()))))
    lines.extend(("", "## Remaining boundaries", "",
                  "Analysis runs against approved local packages with admitted source paths, compiler pins and "
                  "reviewed requirements. Current execution includes approved Solidity packages, bounded Vyper ABI "
                  "profiles, fixed Go and Rust accounting processors, a narrow Go source policy and one native Solana "
                  "System Program profile. Generic Hardhat scripts, Cargo builds outside the two fixed qualified workspaces, "
                  "third-party Go source admission beyond the single pinned constraints package, open-network execution and "
                  "broad claims about production deployments remain outside those tested scopes.", ""))
    return "\n".join(lines)


def main():
    queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
    with closing(queue.db):
        sys.stdout.buffer.write(render(ROOT, lambda job: assessment.report(queue, job)).encode("utf-8"))


if __name__ == "__main__":
    main()
