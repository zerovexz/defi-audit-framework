"""Local assessment CLI built on the existing queue and approved benchmark adapters."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import NamedTemporaryFile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
import assessment_plan
import dashboard
import engine_results
import evidence_review
import evaluation
import ingestion
import knowledge
import defensive_knowledge
import requirement_register
import model_scope
import package_gate
from phase2 import EXIT, Queue, execute
from providers import validate as validate_provider_profiles
import review_board
import research_review
import requirement_coverage
import spec_library
import tool_inventory
import workstreams
import vault
import verification_sources

CATALOG = {
    "amm": {"kind": "vault-amm", "compiler": "solc 0.8.30", "language": "Solidity",
            "build": "Foundry", "manifest": "projects/amm.json",
            "capabilities": ["forge-amm", "fraction-amm", "echidna"]},
    "lending": {"kind": "vault-lending", "compiler": "solc 0.8.30", "language": "Solidity",
                "build": "Foundry", "manifest": "projects/lending.json",
                "capabilities": ["forge-lending", "sympy-lending", "pashov-entry-points"]},
    "erc4626": {"kind": "vault-erc4626", "compiler": "solc 0.8.30", "language": "Solidity",
                "build": "Foundry", "manifest": "projects/erc4626.json",
                "capabilities": ["forge-erc4626", "hypothesis"]},
    "sequence": {"kind": "vault-sequence", "compiler": "solc 0.8.30", "language": "Solidity",
                 "build": "Foundry", "manifest": "projects/sequence.json",
                 "capabilities": ["forge-sequence", "medusa-CorrectSequence", "medusa-IncorrectSequence"]},
}
UNSUPPORTED = ("unrestricted repository execution", "live chain analysis", "automatic family-level security conclusions")
SETUP_REQUIRED = {
    "amm": ("forge", "solc"),
    "lending": ("forge", "solc", "sympy.whl", "mpmath.whl"),
    "erc4626": ("forge", "solc", "openzeppelin-5.4.0.tgz", "hypothesis.whl", "sortedcontainers.whl"),
    "sequence": ("forge", "solc", "medusa"),
}
PROVIDERS = {"boongle": "streaming_completion_verified", "abliterator": "completion_verified",
             "deterministic": "ready", "ai_mock": "optional"}
PROVIDER_RECEIPT = "research/phase20_provider_receipt.json"
PROVIDER_RECEIPT_PIN = "a9b12ffb7e8cb6328036e465f0d06c0a44587946edb0571225974bb4ef49cce6"


def provider_receipt(root):
    path = local_path(root, PROVIDER_RECEIPT)
    if not path.is_file():
        return None
    raw = bounded_read(path, 16384)
    if hashlib.sha256(raw).hexdigest() != PROVIDER_RECEIPT_PIN:
        return None
    return json.loads(raw)


def provider_activity(root):
    path = local_path(root, "runs/ai-spend.sqlite3")
    if not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            return dict(db.execute(
                """SELECT state, COUNT(*) FROM reservation
                   WHERE state IN ('active', 'reserved') AND lease > ? GROUP BY state""", (time.time(),)
            ).fetchall())
    except sqlite3.Error:
        return None


def project_path(root, name):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", name):
        raise Blocked
    return local_path(root, f"projects/local/{name}.json")


def declared_scope(root, name, benchmark):
    if benchmark not in CATALOG:
        raise Blocked
    template = CATALOG[benchmark]
    pin = hashlib.sha256(bounded_read(local_path(root, template["manifest"]), 4096)).hexdigest()
    return {"schema": 1, "project": name, "benchmark": benchmark, "manifest_sha256": pin,
            "source": template["manifest"], "language": template["language"], "build": template["build"],
            "capabilities": template["capabilities"], "authorization": "approved_project_owned_synthetic_fixture",
            "environment": "isolated-local-wsl", "network": False}


def create(root, name, benchmark):
    scope = declared_scope(root, name, benchmark)
    return save_project(root, name, scope)


def save_project(root, name, record):
    path = project_path(root, name)
    data = json.dumps(record, indent=2)
    if len(data) > 1024 * 1024:
        raise Blocked
    path.parent.mkdir(exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        file.write(data)
    return record


def publish_export(root, job, report):
    relative = f"runs/exports/{job}.json"
    path = local_path(root, relative)
    path.parent.mkdir(exist_ok=True)
    data = json.dumps(report, indent=2).encode("utf-8")
    if len(data) > 4 * 1024 * 1024:
        raise Blocked
    temporary = None
    try:
        # Publish only a complete file. An exclusive link preserves a prior immutable export.
        with NamedTemporaryFile(dir=path.parent, prefix=".evidence-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            existing = bounded_read(local_path(root, relative), 4 * 1024 * 1024)
            if existing.replace(b"\r\n", b"\n") != data:
                raise Blocked from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return path


def read_project(root, name):
    return json.loads(bounded_read(project_path(root, name), 1024 * 1024))


def projects(root):
    folder = local_path(root, "projects/local")
    if not folder.exists():
        return []
    records = []
    for path in sorted(folder.glob("*.json")):
        record = read_project(root, path.stem)
        records.append({"project": path.stem, "source": record["source"],
                        "type": record.get("type", "registered_benchmark")})
    return records


def load_scope(root, name):
    scope = read_project(root, name)
    if scope.get("type") == "admitted_package":
        expected = package_gate.make_scope(root, name, scope["source"], scope["manifest_sha256"])
    elif scope.get("type") == "model_suite" and scope.get("project") == name:
        expected = model_scope.from_record(root, scope)
    else:
        expected = declared_scope(root, name, scope.get("benchmark"))
    if json.dumps(scope, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise Blocked
    return scope


def capabilities(root):
    known = {}
    for benchmark, spec in CATALOG.items():
        present = all(local_path(root, "tools/vault-runtime/" + name).is_file()
                      for name in SETUP_REQUIRED[benchmark])
        known[benchmark] = dict(spec, status="available" if present else "unavailable")
    known.update({name: {"status": "unsupported"} for name in UNSUPPORTED})
    known["project_inventory"] = {"status": "available", "execution": "requires_approved_manifest"}
    runtime = local_path(root, "tools/vault-runtime")
    known["amm"]["optional_tools"] = {"echidna": {
        "status": "available" if all(local_path(runtime, name).is_file()
                                    for name in ("echidna", "slither-packages.tar.gz")) else "unavailable",
        "compatibility": "verified_per_run",
    }}
    known["engine_pilots"] = {name: {"status": "available" if all(local_path(runtime, file).is_file()
                                                                for file in files) else "unavailable",
                                     "compatibility": "verified_per_run"}
                              for name, files in {
                                  "halmos": ("forge", "solc", "z3", "phase8-symbolic.tar.gz"),
                                  "counterflow": ("counterflow-solver.tar.gz", "phase8-symbolic.tar.gz"),
                                  "gambit": ("forge", "solc", "gambit-1.0.6"),
                              }.items()}
    known["engine_registry"] = engine_results.describe(root)
    known["approved_package_rule"] = {"status": "available", "scope": "manifest_specific_observations",
                                      "unlisted_property": "outside_current_assessment"}
    if local_path(root, model_scope.SOURCE).is_file():
        known["model_modules"] = model_scope.describe(root)
    known["assessment_planning"] = {"status": "available", "route": "admitted_local_package_or_metadata",
                                    "requires_explicit_approval": True}
    known["staking"] = {"status": "available", "scope": "funded_epoch_calibration",
                        "execution": "requires_approved_manifest"}
    return known


def provider_configuration(root):
    config = json.loads(bounded_read(local_path(root, "config/providers.json"), 65536))
    return {"configuration": "config/providers.json", "network": False,
            "values_read_from_credential_store": False, "required_for_local_analysis": [],
            "profiles": [{"id": row["id"], "role": row["role"], "enabled": row["enabled"],
                          "credential_slots": len(row["credential_names"]), "concurrency": row["concurrency"]}
                         for row in validate_provider_profiles(config)]}


def attach_scope(queue, job, scope):
    # Existing queue rows retain their schema. This table adds the product workflow binding.
    queue.db.execute("""CREATE TABLE IF NOT EXISTS assessment_run(
                      id TEXT PRIMARY KEY REFERENCES task(id), scope TEXT NOT NULL, sha256 TEXT NOT NULL)""")
    data = json.dumps(scope, sort_keys=True, separators=(",", ":"))
    queue.db.execute("INSERT INTO assessment_run VALUES(?,?,?)",
                     (job, data, hashlib.sha256(data.encode("ascii")).hexdigest()))


def report(queue, job):
    result = queue.report(job)
    scope = package_gate.bound_scope(queue, job)
    result["scope"] = scope
    source = result.get("artifact", {}).get("observation")
    result["verification"] = []
    result["engine_results"] = []
    result["evidence_policy"] = {"scope": "recorded_properties_and_inputs",
                                 "empty_result_is_proof": False,
                                 "supported": scope.get("capabilities", []),
                                 "unsupported": list(UNSUPPORTED),
                                 "property_status_outside_scope": "unsupported",
                                 "declared_properties": [check["property"] for check in
                                                         scope.get("specification", {}).get("checks", [])]}
    if isinstance(source, dict):
        result["tool_versions"] = source.get("versions", {})
        result["engine_results"] = engine_results.normalized(source, result["evidence_hash"])
        if scope.get("type") == "model_suite":
            selection = source.get("model_selection")
            if selection and selection != model_scope.selection(scope["modules"], scope["engines"]):
                raise Blocked
            result["model_review"] = {"kind": "synthetic_calibration", "selection": selection,
                                      "solver_disagreements": source.get("solver_disagreements", []),
                                      "independent_protocol_validation": False}
            assurances = [tool for tool in result["engine_results"] if tool["tool"] == "spec-assurance"]
            if assurances:
                checks = assurances[0]["measurements"].get("checks", [])
                result["specification_review"] = {
                    "kind": "reviewed_bounded_specification_controls", "status": assurances[0]["status"],
                    "identity_checks": sum(row["verdict"] == "verified_identity" for row in checks),
                    "contradictions": [row["control"] for row in checks if row["verdict"] == "specification_contradiction"],
                    "incomplete_or_disagreed": [row["control"] for row in checks if row["verdict"] in
                                                {"incomplete", "solver_disagreement", "reference_disagreement"}],
                    "evidence": assurances[0]["evidence"],
                }
        if (scope.get("type") == "admitted_package" and "manifest_sha256" in source
                and scope.get('category') != 'raw-measurements'):
            result["evidence_review"] = evidence_review.assess(queue, result, source, result["evidence_hash"])
        if scope.get("layout"):
            result["layout_review"] = {"evidence_kind": "compiler_layout",
                                       "coverage": "ordinary_compiler_storage_layout",
                                       "validators": [row for row in result["engine_results"]
                                                      if row["tool"] in {"solc-package-layout", "upgrades-core"}]}
        for tool in source.get("tools", []):
            entry = {key: tool[key] for key in ("tool", "status", "code", "version", "wall_ms",
                                               "child_cpu_ms", "cumulative_child_peak_kib", "entries", "model",
                                               "outcomes", "controls", "outcome", "seed", "transaction_limit",
                                               "sequence_length", "workers") if key in tool}
            entry["kind"] = {"sympy-lending": "abstract_model_and_measured_comparison",
                             "pashov-entry-points": "source_inventory",
                             "hypothesis": "sampled_abstract_model",
                             "fraction-amm": "exact_model_and_measured_comparison"
                             }.get(tool["tool"], "deterministic_tool_result")
            result["verification"].append(entry)
    if scope.get("type") == "admitted_package" and "specification" in scope:
        if scope.get('category') == 'raw-measurements':
            result['property_results'] = [{'property': check['property'], 'status': 'unassessed',
                'requirement': None, 'evidence_kind': 'recorded_measurement',
                'reason': 'independent_workflow_assertion_required'} for check in scope['specification']['checks']]
        else:
            result["property_results"] = assessment_plan.property_results(
                scope, result.get("evidence_review", {}), result["status"])
    result["ai"] = {"status": "skipped", "reason": "local_deterministic_assessment"}
    return result


def snapshot(root, queue, name, debug=False):
    scope = read_project(root, name)
    try:
        rows = queue.db.execute("""SELECT task.id FROM task JOIN assessment_run USING (id)
              WHERE json_extract(assessment_run.scope, '$.project') = ?
              ORDER BY task.updated DESC LIMIT 20""", (name,))
        ids = [row["id"] for row in rows]
    except sqlite3.OperationalError as error:
        if "no such table: assessment_run" not in str(error):
            raise
        ids = []
    jobs = []
    for job in ids:
        row = report(queue, job)
        path = local_path(root, f"runs/exports/{job}.json")
        if path.is_file():
            row["export_path"] = path.relative_to(root).as_posix()
        jobs.append(row)
    coverage = requirement_coverage.report(root, lambda job: report(queue, job))
    plan = (assessment_plan.report(root, scope, coverage["requirements"])
            if scope.get("type") in {"admitted_package", "project_inventory"} else None)
    history = None
    for revision in (19, 18, 17, 16, 15, 14):
        index = local_path(root, f"research/phase{revision}_review_index.json")
        if index.is_file():
            history = json.loads(bounded_read(index, 131072))
            break
    return dashboard.overview(name, scope, jobs, engine_results.describe(root), PROVIDERS, debug=debug, plan=plan,
                              coverage=coverage["support_counts"], history=history,
                              verified_anchors=coverage["verified_anchors"], provider_receipt=provider_receipt(root),
                              partial_requirements=coverage["partially_supported"],
                              provider_activity=provider_activity(root))


def mocked_review(result):
    if result.get("artifact_verified") is not True:
        raise Blocked
    observation = result["artifact"]["observation"]
    if observation["code"] == "erc4626_properties_observed":
        cards = review_board.observations(result)
        rules = review_board.RULES
    elif observation["code"] == "amm_controls_verified":
        model, = (row["model"] for row in observation["tools"]
                  if row["tool"] == "fraction-amm" and row["status"] == "completed")
        cards = {}
        for key, index, field in (("C1", 1, "x"), ("C2", 3, "x"), ("C3", 2, "fees"), ("C4", 5, "fees")):
            row = model[index - 1]
            left, right = row["observed"][field], row["expected"][field]
            if row["row"] != index or any(type(n) is not int or not 0 <= n < 2**64 for n in (left, right)):
                raise Blocked
            cards[key] = {"left": left, "right": right, "relation": "equal"}
        rules = ("observed reserve should equal the accounting reference",
                 "observed fee balance should equal the accounting reference")
    else:
        raise Blocked
    output = review_board.review(cards, 2, lambda task, i: (review_board.mock(cards, task, wrong=i == 1), {}),
                                 rules=rules)
    for row in output["workers"]:
        if row["status"] == "reviewed":
            row["status"] = "mock_reviewed"
    return dict(output, status="mock_reviewed", provider_calls=0, evidence_hash=result["evidence_hash"])


def main(argv=None):
    parser = DiagnosticParser(description=__doc__)
    cmd = parser.add_subparsers(dest="action", required=True)
    import auditor_cli
    auditor_cli.configure(cmd.add_parser("audit", help="Operate a durable private defensive assessment."))

    for name in ("capabilities", "providers", "provider-receipt", "provider-config", "projects", "specifications", "inventory",
                 "research-status", "requirement-coverage", "workstreams", "profiles", "external-services", "evidence-routes"):
        cmd.add_parser(name)
    assertions = cmd.add_parser("verify-assertions")
    assertions.add_argument("--plan", required=True)
    assertions.add_argument("--sha256", required=True)
    assertions.add_argument("--job", action="append", default=[])
    assertions.add_argument("--validate-only", action="store_true")
    assertions.add_argument("--adjudication")
    assertions.add_argument("--adjudication-sha256")
    advanced=cmd.add_parser('advanced-engine')
    advanced.add_argument('--profile',choices=('package','curvesim','quint','circom-proof'),required=True)
    advanced.add_argument('--source')
    advanced.add_argument('--manifest-sha256')
    advanced.add_argument('--execute-approved',action='store_true',required=True)
    requirements = cmd.add_parser("requirements")
    requirements.add_argument("--module", choices=model_scope.MODULES)
    requirements.add_argument("--revision", choices=("2", "3", "4", "5", "6", "7"), default="7")
    archives = cmd.add_parser("research-review")
    archives.add_argument("--batch")
    archive_revision = archives.add_mutually_exclusive_group()
    archive_revision.add_argument("--phase15", action="store_true")
    archive_revision.add_argument("--phase16", action="store_true")
    archive_revision.add_argument("--phase17", action="store_true")
    archive_revision.add_argument("--phase18", action="store_true")
    archive_revision.add_argument("--phase19", action="store_true")
    cmd.add_parser("plan").add_argument("project")
    preview = cmd.add_parser("plan-manifest")
    preview.add_argument("project")
    preview.add_argument("--source", required=True)
    preview.add_argument("--manifest-sha256", required=True)
    preview.add_argument("--authorize-local-analysis", required=True, action="store_true")
    models = cmd.add_parser("models")
    models.add_argument("project")
    models.add_argument("--module", action="append", choices=model_scope.MODULES)
    models.add_argument("--engine", action="append", choices=[*model_scope.ENGINE_MODULES, "none"])
    models.add_argument("--native-source")
    models.add_argument("--native-sha256")
    models.add_argument("--vyper-source")
    models.add_argument("--vyper-sha256")
    models.add_argument("--go-source")
    models.add_argument("--go-sha256")
    models.add_argument("--profile", choices=model_scope.ASSESSMENT_PROFILES)
    models.add_argument("--preview", action="store_true")
    models.add_argument("--authorize-local-analysis", action="store_true")
    ingest = cmd.add_parser("ingest")
    ingest.add_argument("project")
    ingest.add_argument("--source", required=True)
    ingest.add_argument("--authorize-local-metadata", required=True, action="store_true")
    enroll = cmd.add_parser("enroll")
    enroll.add_argument("project")
    enroll.add_argument("--source", required=True)
    enroll.add_argument("--manifest-sha256", required=True)
    enroll.add_argument("--authorize-local-analysis", required=True, action="store_true")
    ui = cmd.add_parser("dashboard")
    ui.add_argument("project")
    ui.add_argument("--debug", action="store_true")
    cmd.add_parser("inspect").add_argument("project")
    init = cmd.add_parser("init")
    init.add_argument("project")
    init.add_argument("--benchmark", required=True, choices=list(CATALOG))
    run = cmd.add_parser("start")
    run.add_argument("project")
    run.add_argument("--queue-only", action="store_true")
    for name in ("status", "resume", "cancel", "report", "export", "mock-review"):
        cmd.add_parser(name).add_argument("job")
    grade = cmd.add_parser("evaluate")
    grade.add_argument("job")
    grade.add_argument("--key", required=True)
    grade.add_argument("--key-sha256", required=True)
    history = cmd.add_parser("knowledge")
    history.add_argument("question")
    defensive = cmd.add_parser('defensive-knowledge')
    defensive.add_argument('question')
    defensive.add_argument('--environment')
    defensive.add_argument('--family')
    defensive.add_argument('--limit',type=int,default=5)
    defensive.add_argument('--include-secondary',action='store_true')
    supplemental=cmd.add_parser('curated-history')
    supplemental.add_argument('question')
    supplemental.add_argument('--environment')
    supplemental.add_argument('--limit',type=int,default=5)
    supplemental.add_argument('--include-secondary',action='store_true')
    matrix = cmd.add_parser('coverage-matrix')
    matrix.add_argument('--requirement')
    matrix.add_argument('--area', type=int, choices=range(1, 21))
    matrix.add_argument('--summary', action='store_true')
    matrix.add_argument('--needs-runtime', action='store_true')
    register = cmd.add_parser('requirement-register')
    register.add_argument('--area',type=int)
    register.add_argument('--current-evidence',action='store_true')
    register.add_argument('--obligation')
    workflow = cmd.add_parser('workflow')
    workflow.add_argument('--file', required=True)
    workflow.add_argument('--sha256', required=True)
    workflow.add_argument('--execute-approved', action='store_true')
    workflow.add_argument('--format', choices=('json', 'text'), default='text')
    prepare = cmd.add_parser('prepare-package')
    prepare.add_argument('--file', required=True)
    prepare.add_argument('--sha256', required=True)
    prepare.add_argument('--write-drafts', action='store_true')
    prepare.add_argument('--preview-sha256')
    integrated = cmd.add_parser('assess-package')
    integrated.add_argument('--file', required=True)
    integrated.add_argument('--sha256', required=True)
    integrated.add_argument('--state-reference')
    integrated.add_argument('--state-sha256')
    integrated.add_argument('--execute-approved', action='store_true')
    integrated.add_argument('--approval-sha256')
    observer = cmd.add_parser('observer-draft')
    observer.add_argument('--file',required=True)
    observer.add_argument('--sha256',required=True)
    observer.add_argument('--write-preview-sha256')
    native_draft = cmd.add_parser('native-source-draft')
    native_draft.add_argument('--file',required=True)
    native_draft.add_argument('--sha256',required=True)
    native_draft.add_argument('--write-preview-sha256')
    native_draft.add_argument('--execute-approval-sha256')
    portfolio = cmd.add_parser('assessment-portfolio')
    portfolio.add_argument('--file', required=True)
    portfolio.add_argument('--sha256', required=True)
    scenarios = cmd.add_parser('scenario-coverage')
    scenarios.add_argument('--profile', required=True)
    scenarios.add_argument('--profile-sha256', required=True)
    scenarios.add_argument('--assessment', required=True)
    scenarios.add_argument('--assessment-sha256', required=True)
    scenario_disposition = cmd.add_parser('scenario-disposition')
    for argument in ('policy', 'policy-sha256', 'contract', 'contract-sha256', 'profile',
                     'profile-sha256', 'assessment', 'assessment-sha256'):
        scenario_disposition.add_argument('--' + argument, required=True)
    scenario_audit = cmd.add_parser('scenario-audit')
    scenario_audit.add_argument('--contract', required=True)
    scenario_audit.add_argument('--contract-sha256', required=True)
    scenario_audit.add_argument('--profile', required=True)
    scenario_audit.add_argument('--profile-sha256', required=True)
    scenario_audit.add_argument('--assessment', required=True)
    scenario_audit.add_argument('--assessment-sha256', required=True)
    intake = cmd.add_parser('package-intake')
    intake.add_argument('--source', required=True)
    draft = cmd.add_parser('package-draft')
    draft.add_argument('--source', required=True)
    draft.add_argument('--name', required=True)
    draft.add_argument('--interface', required=True)
    draft.add_argument('--interface-sha256', required=True)
    draft.add_argument('--recorder', help='Required for Solidity, omitted for fixed Vyper and native data profiles.')
    draft.add_argument('--entry', action='append', default=[],
                       help='Select an exact Solidity source path and its local imports. Repeat for multiple roots.')
    draft.add_argument('--write-draft', action='store_true')
    assurance = cmd.add_parser('assurance-profile')
    assurance.add_argument('--profile', choices=('sbf-cpi', 'durable-settlement'), required=True)
    author = cmd.add_parser('assertion-template')
    author.add_argument('--template', required=True, choices=('conservation', 'partition', 'rollback', 'conversion'))
    author.add_argument('--id', required=True)
    author.add_argument('--requirement', required=True)
    author.add_argument('--unit', required=True)
    author.add_argument('--fact', required=True, action='append')
    author.add_argument('--total', type=int)
    author.add_argument('--assumptions', required=True)
    author.add_argument('--limit', required=True)
    author.add_argument('--from-unit')
    author.add_argument('--numerator', type=int)
    author.add_argument('--denominator', type=int)
    author.add_argument('--rounding', choices=('floor', 'ceil'))
    author.add_argument('--basis')
    for action in ('workflow-report', 'workflow-resume'):
        command = cmd.add_parser(action)
        command.add_argument('workflow')
        command.add_argument('--format', choices=('json', 'text'), default='text')
    advisory = cmd.add_parser('workflow-advisory')
    advisory.add_argument('workflow')
    advisory.add_argument('--opinion')
    advisory.add_argument('--sha256')
    args = parser.parse_args(argv)
    try:
        if args.action == "audit":
            result,code=auditor_cli.main(ROOT,args)
            print(result if isinstance(result,str) else json.dumps(result))
            return code
        if args.action == "capabilities":
            result = capabilities(ROOT)
        elif args.action in ('package-intake', 'package-draft', 'assurance-profile'):
            try:
                if args.action == 'assurance-profile':
                    import assurance_profiles
                    result = assurance_profiles.read(ROOT, args.profile)
                else:
                    import package_intake
                    result = (package_intake.inspect(ROOT, args.source) if args.action == 'package-intake' else
                        package_intake.draft(ROOT, args.source, args.name, args.interface, args.interface_sha256,
                                            args.recorder, write=args.write_draft, entries=args.entry))
            except Blocked as exc:
                print(json.dumps({'status': 'blocked', 'code': str(exc) or 'local_profile_invalid'}))
                return 2
        elif args.action == 'assertion-template':
            import specification_authoring
            try:
                conversion = {key: getattr(args, key) for key in ('from_unit', 'numerator', 'denominator', 'rounding', 'basis')}
                if not any(value is not None for value in conversion.values()):
                    conversion = None
                result = specification_authoring.create(ROOT, args.template, args.id, args.requirement, args.unit,
                                                        args.fact, args.total, args.assumptions, args.limit, conversion=conversion)
            except Blocked as exc:
                print(json.dumps({'status': 'blocked', 'code': str(exc) or 'invalid_accounting_template'}))
                return 2
        elif args.action == 'assess-package':
            import integrated_assessment
            try:
                if args.execute_approved:
                    result = integrated_assessment.execute(ROOT,args.file,args.sha256,args.approval_sha256,
                                                           args.state_reference,args.state_sha256)
                else:
                    if args.approval_sha256:
                        raise Blocked('integrated_approval_requires_execute')
                    result = integrated_assessment.preview(ROOT,args.file,args.sha256,args.state_reference,args.state_sha256)
            except (Blocked,OSError,ValueError,KeyError,TypeError) as exc:
                print(json.dumps({'status':'blocked','code':str(exc) or 'integrated_assessment_invalid'}))
                return 2
        elif args.action == 'prepare-package':
            import package_preparation
            try:
                result = package_preparation.prepare(ROOT, args.file, args.sha256, write=args.write_drafts,
                                                     preview_pin=args.preview_sha256)
                print(json.dumps(result))
                return 2 if result['status'] == 'unsupported' else 0
            except (Blocked, OSError, ValueError, KeyError, TypeError) as exc:
                print(json.dumps({'status': 'blocked', 'code': str(exc) if isinstance(exc, Blocked) and str(exc)
                                  else 'package_preparation_invalid'}))
                return 2
        elif args.action in ('workflow', 'workflow-report', 'workflow-resume'):
            import assessment_workflow
            import workflow_evidence
            import workflow_plan

            try:
                if args.action == 'workflow' and not args.execute_approved:
                    result = workflow_plan.preview(workflow_plan.read(ROOT, args.file, args.sha256))
                    print(json.dumps(result))
                    return 0 if result['status'] == 'ready' else 2
                queue = Queue(local_path(ROOT, 'runs/queue.sqlite3'))
                with closing(queue.db):
                    identity = (assessment_workflow.start(ROOT, queue, args.file, args.sha256, attach_scope)
                                if args.action == 'workflow' else args.workflow)
                    if args.action in ('workflow', 'workflow-resume'):
                        assessment_workflow.execute(ROOT, queue, identity, execute, attach_scope)
                    result = assessment_workflow.report(ROOT, queue, identity, lambda job: report(queue, job))
                print(json.dumps(result) if args.format == 'json' else workflow_evidence.render(result))
                return {'reviewed_checks_satisfied': 0, 'not_applicable': 0,
                        'violations_found': 3, 'incomplete': 2}[result['conclusion']['status']]
            except Blocked as exc:
                print(json.dumps({'status': 'blocked', 'code': str(exc) or 'workflow_invalid'}))
                return 2
        elif args.action == 'workflow-advisory':
            import assessment_workflow
            import workflow_advisory

            queue = Queue(local_path(ROOT, 'runs/queue.sqlite3'))
            with closing(queue.db):
                assessed = assessment_workflow.report(ROOT, queue, args.workflow, lambda job: report(queue, job))
            if bool(args.opinion) != bool(args.sha256):
                raise Blocked('opinion_pin_required')
            if args.opinion:
                if not re.fullmatch(r'research/advisories/[a-z][a-z0-9-]{0,47}\.json', args.opinion):
                    raise Blocked('invalid_opinion_path')
                raw = bounded_read(local_path(ROOT, args.opinion), 65536)
                if hashlib.sha256(raw).hexdigest() != args.sha256:
                    raise Blocked('opinion_digest_mismatch')
                result = workflow_advisory.review(assessed, json.loads(raw, object_pairs_hook=package_gate.unique_fields))
                queue = Queue(local_path(ROOT, 'runs/queue.sqlite3'))
                with closing(queue.db):
                    workflow_advisory.record(queue, result)
            else:
                result = workflow_advisory.packet(assessed)
        elif args.action == "providers":
            result = PROVIDERS
        elif args.action == "provider-receipt":
            result = provider_receipt(ROOT) or {"status": "unavailable"}
        elif args.action == "provider-config":
            result = provider_configuration(ROOT)
        elif args.action == "verify-assertions":
            import verification

            try:
                plan = verification.read_plan(ROOT, args.plan, args.sha256)
                bindings = {}
                for pair in args.job:
                    alias, separator, identifier = pair.partition("=")
                    if not separator or alias in bindings:
                        raise Blocked("invalid_evidence_job_binding")
                    bindings[alias] = identifier
                if bool(args.adjudication) != bool(args.adjudication_sha256):
                    raise Blocked("adjudication_pin_required")
                if args.validate_only:
                    if bindings or args.adjudication:
                        raise Blocked("invalid_evidence_job_binding")
                    result = {"status": "validated", "checks": len(plan["checks"]),
                              "packages": sorted(plan["packages"]), "plan_sha256": args.sha256}
                else:
                    queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
                    with closing(queue.db):
                        result = verification.evaluate(plan, bindings, lambda job: report(queue, job))
                    result["plan_sha256"] = args.sha256
                    annotation = (verification.adjudicate(ROOT, args.adjudication, args.adjudication_sha256, result)
                                  if args.adjudication else {"status": "pending"})
                    result["assessment_sha256"] = verification.assessment_digest(result)
                    result["human_adjudication"] = annotation
            except (Blocked, KeyError, TypeError, ValueError, RecursionError) as error:
                reason = str(error) if isinstance(error, Blocked) and str(error) else "invalid_review_plan"
                print(json.dumps({"status": "blocked", "code": reason}))
                return 2
        elif args.action == "evidence-routes":
            result = verification_sources.describe()
        elif args.action == 'advanced-engine':
            sys.path.insert(0,str(ROOT/'tools'))
            import advanced_engine_assurance
            result=advanced_engine_assurance.collect(args.profile,args.source,args.manifest_sha256)
        elif args.action == "specifications":
            result = {"version": "1.0.0", "sha256": model_scope.CATALOG_PIN,
                      "modules": model_scope.describe(ROOT)}
        elif args.action == "inventory":
            result = tool_inventory.read(ROOT)
        elif args.action == "external-services":
            path = local_path(ROOT, "config/external-verification-services.json")
            result = json.loads(bounded_read(path, 32768))
        elif args.action == "profiles":
            result = {name: model_scope.selection(modules, engines)
                      for name, (modules, engines) in model_scope.ASSESSMENT_PROFILES.items()}
        elif args.action == "requirements":
            load_catalog = {"2": spec_library.extended, "3": spec_library.current, "4": spec_library.fourth,
                            "5": spec_library.fifth, "6": spec_library.sixth, "7": spec_library.latest}
            result = load_catalog[args.revision](ROOT)
            if args.module:
                result["requirements"] = [row for row in result["requirements"] if row["module"] == args.module]
        elif args.action == "research-review":
            result = research_review.review(ROOT, args.batch, phase15=args.phase15, phase16=args.phase16,
                                            phase17=args.phase17, phase18=args.phase18, phase19=args.phase19)
        elif args.action == "knowledge":
            result = knowledge.search(ROOT, args.question)
        elif args.action == 'defensive-knowledge':
            result = defensive_knowledge.search(ROOT,args.question,environment=args.environment,
                family=args.family,limit=args.limit,include_secondary=args.include_secondary)
        elif args.action == 'curated-history':
            import curated_history
            try:
                result=curated_history.search(ROOT,args.question,environment=args.environment,limit=args.limit,
                                             include_secondary=args.include_secondary)
            except Blocked as error:
                print(json.dumps({'status':'blocked','code':str(error) or 'supplement_review_required'}))
                return 2
        elif args.action == 'observer-draft':
            import package_observer
            result = package_observer.draft(ROOT,args.file,args.sha256,write_pin=args.write_preview_sha256)
        elif args.action == 'native-source-draft':
            import native_source_draft
            if args.execute_approval_sha256:
                if args.write_preview_sha256:
                    raise Blocked('fresh_native_choose_write_or_execute')
                receipt, result = native_source_draft.execute(
                    ROOT,args.file,args.sha256,args.execute_approval_sha256)
                print(json.dumps({**result,"receipt":receipt}))
                return 0 if result["status"]=="verified" else 2
            result = native_source_draft.draft(ROOT,args.file,args.sha256,args.write_preview_sha256)
        elif args.action == 'assessment-portfolio':
            import assessment_portfolio
            result = assessment_portfolio.assess(ROOT,args.file,args.sha256)
        elif args.action == 'scenario-disposition':
            import scenario_disposition
            result = scenario_disposition.review(ROOT, args.policy, args.policy_sha256, args.contract,
                args.contract_sha256, args.profile, args.profile_sha256, args.assessment, args.assessment_sha256)
        elif args.action == 'scenario-audit':
            import scenario_audit
            result = scenario_audit.review(ROOT, args.contract, args.contract_sha256, args.profile,
                                           args.profile_sha256, args.assessment, args.assessment_sha256)
        elif args.action == 'scenario-coverage':
            import coverage_profile
            result = coverage_profile.review(ROOT, args.profile, args.profile_sha256,
                                             args.assessment, args.assessment_sha256)
        elif args.action == 'coverage-matrix':
            import systematic_coverage
            result = systematic_coverage.make(ROOT, args.requirement, args.area, args.summary, args.needs_runtime)
        elif args.action == 'requirement-register':
            if args.current_evidence:
                sys.path.insert(0,str(ROOT/'tools'))
                import advanced_register_evidence
                result = advanced_register_evidence.load()
            else:
                result = requirement_register.published(ROOT)
            if args.area is not None:
                if args.area not in range(1,21):raise Blocked('invalid_register_area')
                result = dict(result,records=[row for row in result['records'] if row['area']==args.area])
            if args.obligation is not None:
                rows = [row for row in result['records'] if row['id']==args.obligation]
                if not rows:raise Blocked('unknown_register_obligation')
                result = dict(result,records=rows)
        elif args.action == "research-status":
            result = json.loads(bounded_read(local_path(ROOT, "research/historical_intake.json"), 16384))
            result["phase13_reconciliation"] = json.loads(
                bounded_read(local_path(ROOT, "research/defensive_requirements_intake.json"), 16384))
            for revision in (14, 15, 16, 17, 18, 19):
                stored = local_path(ROOT, f"research/phase{revision}_review_index.json")
                if stored.is_file():
                    result[f"phase{revision}_reconciliation"] = json.loads(bounded_read(stored, 131072))
        elif args.action == "projects":
            result = projects(ROOT)
        elif args.action == "inspect":
            result = read_project(ROOT, args.project)
        elif args.action == "plan-manifest":
            project_path(ROOT, args.project)
            scope = package_gate.make_scope(ROOT, args.project, args.source, args.manifest_sha256)
            result = dict(assessment_plan.report(ROOT, scope), registered=False)
        elif args.action == "plan":
            scope = read_project(ROOT, args.project)
            if scope.get("type") == "admitted_package":
                scope = load_scope(ROOT, args.project)
            elif scope.get("type") != "project_inventory":
                raise Blocked
            database = local_path(ROOT, "runs/queue.sqlite3")
            qualifications = {}
            if database.is_file():
                local_path(ROOT, "runs/queue.sqlite3-journal")
                queue = Queue(database)
                with closing(queue.db):
                    qualifications = requirement_coverage.report(ROOT, lambda job: report(queue, job))["requirements"]
            result = assessment_plan.report(ROOT, scope, qualifications)
        elif args.action == "ingest":
            record = ingestion.inventory(ROOT, args.source)
            result = save_project(ROOT, args.project, dict(record, project=args.project))
        elif args.action == "init":
            result = create(ROOT, args.project, args.benchmark)
        elif args.action == "enroll":
            scope = package_gate.make_scope(ROOT, args.project, args.source, args.manifest_sha256)
            result = save_project(ROOT, args.project, scope)
        elif args.action == "models":
            if args.engine and "none" in args.engine and args.engine != ["none"]:
                raise Blocked
            engines = [] if args.engine == ["none"] else args.engine
            packages = {}
            for profile in ("native", "vyper", "go"):
                source = getattr(args, profile + "_source")
                pin = getattr(args, profile + "_sha256")
                if source is not None or pin is not None:
                    if not (source and pin and args.authorize_local_analysis):
                        raise Blocked
                    packages[profile] = (source, pin)
            if args.authorize_local_analysis and not packages:
                raise Blocked
            project_path(ROOT, args.project)
            modules = args.module or model_scope.MODULES
            if args.profile:
                if args.module or args.engine or packages:
                    raise Blocked
                modules, engines = model_scope.ASSESSMENT_PROFILES[args.profile]
            scope = model_scope.scope(ROOT, args.project, modules, engines, **packages)
            result = dict(scope, registered=False) if args.preview else save_project(ROOT, args.project, scope)
        else:
            local_path(ROOT, "runs/queue.sqlite3-journal")
            queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
            with closing(queue.db):
                if args.action in {"requirement-coverage", "workstreams"}:
                    coverage = requirement_coverage.report(ROOT, lambda job: report(queue, job))
                    if args.action == "workstreams":
                        coverage = workstreams.report(ROOT, coverage)
                    print(json.dumps(coverage))
                    return 0
                if args.action == "dashboard":
                    print(snapshot(ROOT, queue, args.project, debug=args.debug))
                    return 0
                if args.action == "start":
                    scope = load_scope(ROOT, args.project)
                    if scope.get("type") == "admitted_package":
                        kind = "vault-package"
                        available = all(row["status"] == "selected" for row in assessment_plan.engine_steps(ROOT, scope)
                                        if row["role"] == "required")
                    elif scope.get("type") == "model_suite":
                        kind, available = "vault-models", True
                    else:
                        kind = CATALOG[scope["benchmark"]]["kind"]
                        available = capabilities(ROOT)[scope["benchmark"]]["status"] == "available"
                    if not available:
                        print('{"status":"unavailable","code":"required_fixture_runtime_missing"}')
                        return 2
                    job = queue.submit(kind, vault.input_digest(ROOT, kind, scope),
                                       on_create=lambda job_id: attach_scope(queue, job_id, scope))
                    if not args.queue_only:
                        execute(queue, ROOT, job)
                else:
                    job = args.job
                    if not re.fullmatch(r"[a-f0-9]{32}", job):
                        raise Blocked
                    previous = report(queue, job)
                    if args.action == "evaluate":
                        print(json.dumps(evaluation.score(ROOT, previous, args.key, args.key_sha256)))
                        return 0
                    if args.action == "mock-review":
                        print(json.dumps(mocked_review(previous)))
                        return 0
                    if args.action == "resume":
                        if load_scope(ROOT, previous["scope"]["project"]) != previous["scope"]:
                            raise Blocked
                        execute(queue, ROOT, job)
                    elif args.action == "cancel":
                        queue.cancel(job)
                result = report(queue, job)
                if args.action == "export":
                    if result.get("artifact_verified") is not True:
                        raise Blocked
                    path = publish_export(ROOT, job, result)
                    result = {"status": result["status"], "artifact_verified": True,
                              "export": path.relative_to(ROOT).as_posix()}
                elif args.action != "report":
                    result.pop("artifact", None)
            print(json.dumps(result))
            return 4 if result.get("artifact_verified") is False else EXIT[result["status"]]
        print(json.dumps(result))
        return 0
    except Blocked as error:
        code=str(error)
        print(json.dumps({"status":"blocked","code":code if args.action=="audit" and re.fullmatch(r"[a-z0-9_]{1,100}",code)
                          else "assessment_scope_or_artifact_invalid"}))
        return 2
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RecursionError):
        print('{"status":"blocked","code":"assessment_scope_or_artifact_invalid"}')
        return 2


if __name__ == "__main__":
    sys.exit(main())
