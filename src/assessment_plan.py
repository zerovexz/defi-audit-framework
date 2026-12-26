"""Explain an approved local plan without selecting engines from source patterns."""
import engine_results
import spec_library
import package_compatibility


CAPABILITY_ENGINES = {
    "compile": ("solc", "required"),
    "architecture": ("pashov", "required"),
    "observations": ("forge", "required"),
    "static_analysis": ("slither", "optional"),
    "clock_source_policy": ("semgrep", "required"),
    "storage_layout": ("solc", "optional"),
    "upgrade_validation": ("upgrades-core", "optional"),
}
HOST_METHOD = {"engine": "fraction", "capability": "independent_relation_review",
               "role": "post_run_review", "status": "selected", "missing_dependencies": []}


def engine_steps(root, scope):
    registry = engine_results.describe(root)
    steps = []
    for capability in scope["capabilities"]:
        if capability not in CAPABILITY_ENGINES:
            steps.append({'engine': None, 'capability': capability, 'role': 'required', 'status': 'unsupported',
                'missing_dependencies': [], 'limitation': 'No admitted adapter maps this required capability.',
                'shared_components': []})
            continue
        name, role = CAPABILITY_ENGINES[capability]
        row = registry[name]
        steps.append({"engine": name, "capability": capability, "role": role,
                      "status": "selected" if row["status"] == "available" else "unavailable",
                      "missing_dependencies": row["missing_dependencies"], "limitation": row["limitation"],
                      "shared_components": row["shared_components"]})
    if scope.get("review") == "recorded_relations":
        steps.append(HOST_METHOD.copy())
    return steps


def property_results(scope, review, run_status):
    observations = {item["property"]: item for item in review.get("observations", []) if "property" in item}
    checks = scope.get("specification", {}).get("checks", [])
    output = []
    for spec in checks:
        item = observations.get(spec["property"])
        status = "planned" if run_status in {"pending", "running"} else "incomplete"
        if item:
            if spec["origin"] == "calibration_control":
                status = "calibration_detected" if item["verdict"] == "mismatch" else "calibration_missed"
            else:
                status = item["verdict"]
        row = {"property": spec["property"], "status": status, "requirement": spec.get("requirement"),
               "evidence_kind": "implementation_observation" if item else "unmeasured"}
        if item:
            row.update(row=item["row"], expected=item["expected"], observed=item["observed"])
        output.append(row)
    return output


def report(root, scope, qualification=None):
    admitted = scope["type"] == "admitted_package"
    inventory = scope["inventory"] if admitted else scope
    category = scope.get("category")
    applications = scope.get("requirement_binding", {}).get("applications", {})
    checks = scope.get("specification", {}).get("checks", [])
    mapped = set(applications.values())
    catalog = spec_library.latest(root)
    requirements = catalog["requirements"]
    steps = engine_steps(root, scope) if admitted else []
    qualification = qualification or {}
    matching = [dict(row, support=qualification.get(row["id"], {}).get("support", row["support"]),
                     coverage_status=qualification.get(row["id"], {}).get("status", "unverified"))
                for row in requirements if category in row["categories"] and row["id"] not in mapped]
    languages = set(inventory["languages"])
    declared = inventory["compiler"]["declared_foundry_solc"]
    incompatibilities = []
    if declared and declared.removeprefix("v") != "0.8.30":
        incompatibilities.append({"route": "pinned_solidity", "declared": declared, "available": "0.8.30"})
    unsupported_languages = languages - {"Solidity"}
    reasons = []
    if not admitted:
        reasons.append("review_and_pin_executable_manifest")
    review_mode = scope.get('review')
    property_operation = 'observations' in scope.get('capabilities', []) or review_mode is not None
    if admitted and property_operation and not checks and review_mode not in {'funded_epoch','integer_math'}:
        reasons.append("no_approved_property_specification")
    if admitted and review_mode not in {None,'recorded_relations','funded_epoch','integer_math'}:
        reasons.append('unsupported_review_mode')
    compatibility = None
    if admitted and review_mode == 'recorded_relations':
        compatibility = package_compatibility.inspect(root,scope)
        if compatibility['status'] != 'ready':
            reasons.append('incompatible_approved_source_route')
    if incompatibilities:
        reasons.append('incompatible_declared_toolchain')
    if admitted and scope.get('language') not in (None, 'Solidity'):
        reasons.append('unsupported_executable_language')
    if any(step['status'] == 'unsupported' for step in steps):
        reasons.append('unsupported_required_capability')
    ready = admitted and not reasons and all(step["status"] == "selected" for step in steps if step["role"] == "required")
    return {"schema": 1, "project": scope["project"], "source": scope["source"],
            "scope": scope["type"], "network": False,
            "status": "ready" if ready else "blocked" if admitted else "metadata_only",
            "manifest_sha256": scope.get("manifest_sha256"), "category": category,
            "language": scope.get("language"), "build_route": scope.get("build"),
            "execution_route": scope.get("execution_route"), "source_policy": scope.get("source_policy"),
            "inventory": {key: inventory[key] for key in
                          ("languages", "build_systems", "compiler", "dependencies", "sources", "tests", "manifests")},
             "engine_steps": steps, "operator_review": reasons,
             'execution_evidence': 'unmeasured',
             'compatibility': compatibility,
             'readiness_boundary': 'A plan can be ready for the admitted local operation; dependency presence does not establish successful execution or property coverage.',
            "property_checks": [{**row, "planning_status": "approved_local_specification"} for row in checks],
            "applicable_requirements": sorted(mapped),
            "requirements_to_review": [{"id": row["id"], "title": row["title"],
                                        "status": "unsupported" if row["support"] == "documented" else "unmapped",
                                        "support": row["support"], "coverage_status": row["coverage_status"],
                                        "assumptions": row["assumptions"],
                                        "interfaces": row["interfaces"], "candidate_methods": row["engines"],
                                        "reason": "declared_category_only",
                                        "review": "establish_applicability_and_bind_reviewed_local_check"} for row in matching],
            "missing_specifications": sorted(row["id"] for row in matching if row["support"] != "documented"),
            "unsupported_requirements": sorted(row["id"] for row in matching if row["support"] == "documented"),
            "unsupported_execution_languages": sorted(unsupported_languages),
            "incompatible_toolchains": incompatibilities,
            "requirement_catalog": {"path": spec_library.LATEST_SOURCE, "sha256": catalog["sha256"],
                                    "version": catalog["version"]},
            "bound_requirement_catalog": scope.get("requirement_binding"),
            "evidence_boundary": "Only recorded observations and reviewed claims support a conclusion."}
