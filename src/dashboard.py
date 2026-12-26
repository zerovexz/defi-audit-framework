"""Terminal snapshot of a saved assessment and credential-free diagnostics."""
from collections import Counter


def overview(project, scope, jobs, engines, providers, *, debug=False, plan=None, coverage=None, history=None,
             verified_anchors=None, provider_receipt=None, provider_activity=None, partial_requirements=()):
    features = scope.get("capabilities", [])
    if isinstance(features, dict):
        features = features.get("supported", [])
    lines = [f"Assessment  {project}", f"Source      {scope['source']}",
             f"Category    {scope.get('category', scope.get('benchmark', 'metadata only'))}",
             "Supported   " + ", ".join(features),
             f"Evidence    { {'model_suite': 'synthetic models and bounded controls', 'admitted_package': 'local implementation observations'}.get(scope.get('type'), 'scope-specific evidence')}",
             "Unavailable scope  live chain analysis and unrestricted repository execution",
             "", "Providers   " + "  ".join(f"{key}={value}" for key, value in providers.items()),
             "AI usage    0 live calls | 0 tokens | $0.00 for local assessments",
             "", "Runtime availability and implemented adapters"]
    if provider_receipt:
        review = provider_receipt["evidence_calibration"]
        metrics = (f"Last live worker review  {review['input_tokens']} input / {review['output_tokens']} output tokens | "
                   f"${review['provider_reported_cost_usd']} reported | {review['citations_correct']}/{review['claim_count']} citations | "
                   f"{review['unsupported_claims_rejected']}/{review['unsupported_claims']} unsupported claims rejected")
        position = lines.index("") + 3
        lines.insert(position, metrics)
        primary = provider_receipt.get("primary_calibration")
        if primary and primary["status"] == "reviewed":
            position += 1
            lines.insert(position, f"Last live primary review  {primary['input_tokens']} input / "
                         f"{primary['output_tokens']} output tokens | "
                         f"{primary['verdicts_correct']}/{primary['claim_count']} verdicts | "
                         f"{primary['citations_correct']}/{primary['claim_count']} citations")
        if provider_activity is not None:
            lines.insert(position + 1, f"Live assignments   {provider_activity.get('active', 0)} active | "
                         f"{provider_activity.get('reserved', 0)} reserved")
    if scope.get("modules"):
        lines.insert(4, "Modules     " + " ".join(scope["modules"]))
        lines.insert(5, "Selected    " + (", ".join(scope.get("engines", [])) or "exact reference only"))
    available = [row for row in engines.values() if row["status"] == "available"]
    methods = sum(row.get("role") == "evaluation_method" for row in available)
    lines.append(f"  {len(available)}/{len(engines)} runtime closures available | {methods} distinct evaluation methods")
    lines.extend(f"  {engine:<13} {row['status']:<12} {row['capability']}" +
                 (f" | pinned {row['pinned_version']}" if row.get("pinned_version") else "") +
                 (" | missing " + ", ".join(row["missing_dependencies"]) if row.get("missing_dependencies") else "")
                 + (f" | {row['role']}" if debug and row.get("role") else "")
                 + (" | shares " + ", ".join(row["shared_components"]) if debug and row.get("shared_components") else "")
                 for engine, row in engines.items())
    if debug:
        lines.extend(("", "Scope diagnostics", f"  SHA-256 {scope.get('manifest_sha256', 'not admitted')}",
                      "  Runner network disabled", "  Raw stdout, stderr and credential fields omitted"))
    if plan:
        lines.extend(("", "Assessment plan",
                      f"  {plan['status']} | {len(plan['property_checks'])} approved checks | "
                      f"{len(plan['requirements_to_review'])} requirements to review"))
        for step in plan["engine_steps"]:
            lines.append(f"  {step['engine']:<13} {step['status']} ({step['role']})")
        for requirement in plan["requirements_to_review"]:
            lines.append(f"  Review {requirement['id']} ({requirement.get('status', 'unmapped')})")
    if coverage:
        lines.extend(("", "Requirement coverage", "  " + " | ".join(
            f"{status}={count}" for status, count in sorted(coverage.items()))))
    if verified_anchors is not None:
        lines.append(f"  {verified_anchors} verified queue evidence anchors")
    if partial_requirements:
        lines.append(f"  {len(partial_requirements)} partial requirement(s) outside the fully supported total")
    if history:
        lines.append(f"  History {history['lines_screened']} lines screened | "
                     f"{history['distinct_defensive_claims']} reconciled defensive claims")
    lines.extend(("", "Recent tasks"))
    if not jobs:
        lines.append("  No saved jobs.")
    for job in jobs:
        lines.append(f"  {job['id']}  {job['status']}  {job['code']}")
        if job.get("artifact_verified"):
            lines.append(f"    Evidence {job['evidence_hash']}")
            lines.append(f"    Report: src/assessment.py report {job['id']}")
            if job.get("export_path"):
                lines.append(f"    Export: {job['export_path']}")
        for row in job["engine_results"]:
            usage = row["resources"]
            cpu = usage["child_cpu_ms"]
            rss = usage["cumulative_child_peak_kib"]
            lines.append(f"    {row['tool']:<29} {row['status']:<12} "
                         f"CPU {str(cpu) + ' ms' if cpu is not None else 'n/a'}  "
                         f"Peak child RSS {str(rss) + ' KiB' if rss is not None else 'n/a'}"
                         + (f"  {row['code']}" if row["code"] else ""))
            if debug:
                details = row["measurements"]
                diagnostics = ", ".join(str(item.get("errorCode", "unknown"))
                                        for item in details.get("diagnostics", []))
                lines.append(f"      version={row['version'] or 'unrecorded'} | "
                             f"wall_ms={usage['wall_ms']} | timeout_s={usage['timeout_seconds']} | "
                             f"evidence_index={row['evidence']['tool_index']}" +
                             (f" | compiler_codes={diagnostics}" if diagnostics else ""))
            if row["measurements"].get("warnings"):
                lines.append(f"      {len(row['measurements']['warnings'])} unadjudicated static observations")
            checks = row["measurements"].get("checks", [])
            if checks:
                details = sorted({item["property"] for item in checks if "property" in item})
                lines.append(f"      {len(checks)} check rows" + (" | " + ", ".join(details) if details else ""))
                if row["tool"] in {"semgrep", "staticcheck"}:
                    lines.append(f"      {sum(len(check.get('hits', [])) for check in checks)} source policy findings")
        review = job.get("evidence_review", {})
        if review:
            lines.append(f"    Review {review['status']} | {len(review.get('observations', []))} checked rows | "
                         f"{len(review.get('findings', []))} grouped discrepancies")
        if job.get("property_results"):
            totals = Counter(row["status"] for row in job["property_results"])
            lines.append("    Properties " + " | ".join(f"{status}={count}" for status, count in sorted(totals.items())))
            if debug:
                lines.extend(f"      {row['property']} {row['status']}" for row in job["property_results"])
        if "layout_review" in job:
            for validator in job["layout_review"]["validators"]:
                checks = validator["measurements"].get("checks", [])
                if any(check.get("disagreement") for check in checks):
                    lines.append("    Storage validators disagreed on a compiler control")
        if "specification_review" in job:
            review = job["specification_review"]
            lines.append(f"    Specification controls | {review['identity_checks']} verified identities | "
                         f"{len(review['contradictions'])} detected contradictions | "
                         f"{len(review['incomplete_or_disagreed'])} incomplete or disagreed")
        if "model_review" in job:
            review = job["model_review"]
            lines.append(f"    Synthetic models | {len(review['solver_disagreements'])} solver disagreements")
    return "\n".join(lines)
