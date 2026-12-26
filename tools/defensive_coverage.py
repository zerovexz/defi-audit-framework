"""Inventory documented obligations and distinct evidence tiers across the local corpus."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assessment
import circom_proof_evidence
import astra_vault_evidence
import constant_product_evidence
import defensive_catalog
import engine_results
import litesvm_evidence
from foundation import Blocked, DiagnosticParser, ROOT, local_path
from phase2 import Queue
import phase26_evidence
import requirement_coverage
import reward_epochs_evidence
import reviewed_candidates
import sensitivity_assurance
import spec_library
import verification_phase25
import verification_suite
import weighted_lp_evidence


def coverage(root, read_job):
    scope = defensive_catalog.gaps(root)
    catalog = spec_library.latest(root)["requirements"]
    qualified = requirement_coverage.report(root, read_job)["requirements"]
    suite = verification_suite.grade(root, read_job, verification_suite.PHASE24_RUBRIC_SHA256)
    next_suite = verification_phase25.review(root, read_job)
    model = sensitivity_assurance.review(root, read_job)
    conformance = phase26_evidence.conformance(root, read_job)
    withdrawal = astra_vault_evidence.published(root, read_job)
    pool = constant_product_evidence.published(root, read_job)
    circuit = circom_proof_evidence.published(root, read_job)
    transfer = litesvm_evidence.published(root, read_job)
    rewards = reward_epochs_evidence.published(root, read_job)
    candidates = reviewed_candidates.published(root, read_job)
    weighted = weighted_lp_evidence.published(root, read_job)
    implementation_closures = {**next_suite["closures"], phase26_evidence.CONFORMANCE: conformance,
                               litesvm_evidence.REQUIREMENT: transfer,
                               astra_vault_evidence.REQUIREMENT: withdrawal,
                                constant_product_evidence.REQUIREMENT: pool}
    implementation_closures[reward_epochs_evidence.REQUIREMENT] = rewards
    implementation_closures.update(candidates)
    implementation_closures[weighted_lp_evidence.REQUIREMENT] = weighted
    independent = {}
    for portfolio in (suite, next_suite):
        for kind, requirements in portfolio["verified_by_kind"].items():
            for requirement, checks in requirements.items():
                independent.setdefault(requirement, {}).setdefault(kind, []).extend(checks)
    independent.setdefault(sensitivity_assurance.REQUIREMENT, {})["model"] = model["checks"]
    independent.setdefault(phase26_evidence.CONFORMANCE, {})["implementation"] = conformance["checks"]
    independent.setdefault(astra_vault_evidence.REQUIREMENT, {})["implementation"] = withdrawal["checks"]
    independent.setdefault(constant_product_evidence.REQUIREMENT, {})["implementation"] = pool["checks"]
    independent.setdefault(litesvm_evidence.REQUIREMENT, {})["implementation"] = transfer["checks"]
    independent.setdefault(reward_epochs_evidence.REQUIREMENT, {})["implementation"] = rewards["checks"]
    for requirement, evidence in candidates.items():
        independent.setdefault(requirement, {})['implementation'] = evidence['checks']
    independent.setdefault(weighted_lp_evidence.REQUIREMENT, {})['implementation'] = weighted['checks']
    independent.setdefault(circuit["requirement"], {})["proof"] = circuit["checks"]
    runtime = engine_results.describe(root)
    rows = []
    for item in catalog:
        key = item["id"]
        evidence = qualified[key]
        anchor = evidence.get("evidence")
        tier = evidence["support"]
        benchmark = independent.get(key, {})
        rows.append({"module": item["module"], "id": key, "requirement": item["title"],
                     "assumptions": item["assumptions"], "acceptance": item.get("expected", "See catalog and bound artifact."),
                     "available_methods": [name for name in item["engines"] if runtime.get(name, {}).get("status") == "available"],
                     "catalog_methods": item["engines"],
                     "operational_evidence": evidence["status"],
                     "abstract_model": anchor if tier == "model" else None,
                     "implementation": anchor if tier == "implementation" else None,
                     "other_evidence": anchor if tier in {"compiler", "constraint", "proof"} else None,
                     "evidence_kind": tier, "benchmark_checks": benchmark,
                     "limitations": item["limitations"], "taxonomy": item["taxonomy"],
                     "provenance": item.get("provenance")})
    ids = {row["id"] for row in rows}
    for item in scope["gaps"]:
        if item["id"] in ids:
            raise Blocked
        key = item["id"]
        ids.add(key)
        implementation = implementation_closures.get(key)
        abstract_model = model if key == sensitivity_assurance.REQUIREMENT else None
        proof = circuit if key == circuit["requirement"] else None
        anchor = implementation or abstract_model or proof
        kind = "implementation" if implementation else "model" if abstract_model else "proof" if proof else "none"
        methods = list(item["methods"])
        if key == litesvm_evidence.REQUIREMENT:
            methods = ['litesvm', 'candidate Mollusk']
        if proof:
            methods = ['circom', 'circom-proof']
        if abstract_model:
            methods.append("salib")
        if key == phase26_evidence.CONFORMANCE:
            methods.extend(name for name in ("geth-evm", "forge") if name not in methods)
        rows.append({"module": item["module"], "id": item["id"], "requirement": item["requirement"],
                     "assumptions": item["assumptions"], "acceptance": item["acceptance"],
                     "available_methods": [name for name in methods if runtime.get(name, {}).get("status") == "available"],
                     "catalog_methods": methods,
                      "operational_evidence": "verified" if anchor else "unsupported",
                     "evidence_kind": kind, "abstract_model": abstract_model, "implementation": implementation,
                      "other_evidence": proof, "benchmark_checks": independent.get(key, {}),
                     "limitations": anchor["limitations"] if anchor else "Acceptance gate open.",
                     "taxonomy": [], "provenance": defensive_catalog.PATH})
    return {"schema": 2, "requirements": rows, "total": len(rows),
             "unsupported": sum(row["operational_evidence"] == "unsupported" for row in rows),
             "partial": sum(row["operational_evidence"] == "partial" for row in rows),
            "bounded_anchors": sum(row["operational_evidence"] == "verified" for row in rows),
            "separately_graded_requirements": sum(bool(row["benchmark_checks"]) for row in rows),
            "excluded_taxonomy": scope["excluded"], "notes": scope["scope"]}


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def link(anchor, label):
    return f"[{label}](../runs/exports/{anchor['job']}.json)" if anchor else "—"


def render(result):
    rows = sorted(result["requirements"], key=lambda row: (row["module"], row["id"]))
    out = ["# Defensive coverage and open obligations", "",
           f"{result['total']} tracked obligations. {result['bounded_anchors']} fully supported within their bounds, "
           f"{result['partial']} partial, and {result['unsupported']} unsupported. "
           f"{result['separately_graded_requirements']} requirements have successful, separate benchmark checks linked in this record.", "",
           "The denominator describes the documented local program. A bounded evidence anchor establishes the stated check "
           "within its recorded assumptions. Availability identifies method prerequisites present. An empty benchmark cell means "
           "this record lacks an independently graded binding for the requirement. [Astra handover results](ASTRA_HANDOVER_RESULTS.md) · [Phase 26 results](PHASE26_RESULTS.md) · [Phase 25 results](PHASE25_RESULTS.md) · "
           "[Phase 25 grading key](../tests/labels/p25-multisource.json) · [Phase 24 results](PHASE24_RESULTS.md)", "",
           "|Module and requirement|Assumptions|Available methods / reviewed candidates|Operational evidence|Model|Implementation|Compiler, constraint, proof|Separate benchmark|Limit and acceptance gate|",
           "|---|---|---|---|---|---|---|---|---|"]
    for row in rows:
        availability = ", ".join(row["available_methods"]) or "—"
        candidates = [method for method in row["catalog_methods"] if method not in row["available_methods"]]
        methods = availability + (" / " + ", ".join(candidates) if candidates else "")
        benchmark = ", ".join(f"{kind.replace('_', ' ')} {len(checks)}"
                              for kind, checks in sorted(row["benchmark_checks"].items())) or "—"
        result_link = row["evidence_kind"]
        fields = (f"{row['module']} · `{row['id']}` · {row['requirement']}", row["assumptions"],
                  methods, row["operational_evidence"], link(row["abstract_model"], "Bound model"),
                  link(row["implementation"], "Observed implementation"), link(row["other_evidence"], result_link),
                  benchmark, row["limitations"] + " " + row["acceptance"])
        out.append("|" + "|".join(cell(field) for field in fields) + "|")
    out.extend(["", "## Supplied taxonomy areas outside the local protocol program", ""])
    out.extend(f"- Section {item['taxonomy']}. {item['reason']}" for item in result["excluded_taxonomy"])
    out.extend(["", "[Local taxonomy](../defi-security-taxonomy.md) · "
                "[OWASP Smart Contract Security Verification Standard](https://scs.owasp.org/SCSVS/)", ""])
    return "\n".join(out)


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--markdown", action="store_true")
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            result = coverage(ROOT, lambda job: assessment.report(queue, job))
        if args.markdown:
            sys.stdout.buffer.write(render(result).encode("utf-8"))
        else:
            print(json.dumps(result, sort_keys=True))
        return 0
    except (Blocked, ValueError, OSError, TypeError, KeyError):
        print('{"status":"blocked","code":"coverage_evidence_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
