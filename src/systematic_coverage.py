"""Join the frozen coverage catalogs, actual adapter availability and reviewed history links."""
from collections import Counter, defaultdict
from hashlib import sha256
import json

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields
import curated_history
import defensive_knowledge
import engine_results
import requirement_register

CATALOG = "research/advanced-program/current-coverage.json"
REGISTER = "research/advanced-program/requirement-register-evidence-v4.json"
OVERLAY = "research/advanced-program/gate-adjudication/current-v4.json"
LEDGER = "research/advanced-program/history/candidate-dispositions-v2.jsonl"
LINKS = "specifications/coverage/historical-crosswalk.json"
EXTENSIONS = "research/executable-assurance/extensions.json"
CURATION = "research/executable-assurance/curation/3e79f76f336d1d608a0307193506825f0b77aac97ce5544bfcde2d376ab802b6/publication.json"
ADDITIONAL_EXTENSIONS = "research/breadth-assurance/extensions.json"
ADDITIONAL_CURATION = "research/executable-assurance/curation/66d1c0498dc6928ae9abf324f7d17f4859eb6ca21943ec542273ad3fa3f11691/publication.json"
BREADTH_DISPOSITIONS = "research/breadth-assurance/history/review-dispositions.json"
RESERVE_FOLLOWUPS = "research/reserve-settlement/implementation-followups.json"
RESERVE_CURATION = "research/executable-assurance/curation/66f381b3e0350da618406e8b1886a02d687418001e88fef5115198e3339f0fed/publication.json"
RESERVE_HISTORY_DISPOSITIONS = "research/reserve-settlement/history/review-dispositions.json"
PINS = {
    RESERVE_HISTORY_DISPOSITIONS:"059d059cf2732942ba19821787fd637a48563ceac5e362faadf4bf409416610e",
    RESERVE_CURATION:"e9bcf439c8d736352e8b4cd288368520263cab566ee5f6a223c8d6b65980f488",
    RESERVE_FOLLOWUPS:"449a3173d898c7f23253a7bf44b2677c346ab6613dd08fc133d21b8bdf175fe8",
    BREADTH_DISPOSITIONS:"db3d59ac2ab755a5b40af3f7118497b90dc3d258b2a3abdce2103b84cc7b6ed9",
    ADDITIONAL_CURATION:"6fd6234bee7236f19f6954a7c4614ca137f41bfcd795be17dc40e554585258b2",
    ADDITIONAL_EXTENSIONS:"e071d5528b2a93164d464524c39313b78e614fe588429e2e9057f03cb1f27698",
    CURATION:"f359244e36edf43c75dc0fa8f824f3663529c057e49b3c6aec75acf25fa34b82",
    EXTENSIONS:"e97f124fb4cb0c6d07250f8e8cbd9a4df5d460052e715b8420fe72e6398bbb10",
    CATALOG:"aa316780dac51a767719465471dbc9e4c45d276642a6ddb61f12165d3dcd50ad",
    REGISTER:"62c3b63f3cca09fcf82fee14a14370ec44fe27da5a426c406b6f4456acd77f81",
    OVERLAY:"2f85239efa5ca88bbfbd8b1adbcfae6f97f2a8f484a23fb73212c310e355605a",
    LEDGER:"dfc4dffe72efdb0f48aa2ebfe49e719ae7c26c644c53e9ae7c6bec4ea3cf09f1",
    LINKS:"604e2db799f7975a6a362a7bd7222bc176be20874956a1ab8c6e1de554a87915",
}


def pinned(root, path, digest):
    raw = bounded_read(local_path(root, path), 16 << 20)
    if sha256(raw).hexdigest() != digest:
        raise Blocked("systematic_coverage_input_changed")
    return raw


def document(root, path):
    return json.loads(pinned(root,path,PINS[path]),object_pairs_hook=unique_fields)


def archive(root):
    rows = (json.loads(line, object_pairs_hook=unique_fields)
            for line in pinned(root, LEDGER, PINS[LEDGER]).splitlines())
    seen, dispositions, kinds, years = set(), Counter(), Counter(), Counter()
    for row in rows:
        identity = row["id"]
        if identity in seen or row["candidate_incident_identity_validated"] is not False:
            raise Blocked("invalid_candidate_disposition")
        seen.add(identity)
        dispositions[row["disposition"]] += 1
        kinds[row["archive_kind"]] += 1
        if row["reported_year"]:
            years[row["reported_year"]] += 1
    return {"candidate_records":len(seen),"dispositions":dict(dispositions),
            "candidate_kinds":dict(kinds),"reported_years":dict(years),
            "incident_confirmation":"not_established_by_candidate_metadata"}


def historical(root, valid_ids):
    _, base, sources = defensive_knowledge.load(root)
    _, extra = curated_history.load(root)
    records = {row["id"]:row for row in base}
    links = defaultdict(list)
    witnessed = set()
    for row in document(root,LINKS)["links"]:
        identity = row["obligation"], row["record"]
        if (row["obligation"] not in valid_ids or identity in witnessed
                or row["relationship"] not in {"direct","related"}):
            raise Blocked("unreviewed_history_coverage_link")
        witnessed.add(identity)
        record=records[row["record"]]
        if record["attribution"] != "primary_reported":
            raise Blocked("history_coverage_primary_attribution_required")
        links[row["obligation"]].append({
            **row, "title":record["title"],"date":record["incident_date"],
            "attribution":record["attribution"],"environment":record["environment"],
            "protocol_families":record["protocol_family"],
            "sources":[sources[sid]["url"] for sid in sorted({i["source_id"] for i in record["citations"]})],
            "scope":"defensive_context",
        })
    eligible = Counter(row["attribution"] for row in base + extra)
    seen_sources = set()
    for path in (CURATION,ADDITIONAL_CURATION,RESERVE_CURATION):
        curation = document(root,path)
        if curation["complete"] is not True or curation["verification_credit"] != 0:
            raise Blocked("systematic_coverage_unapproved_curation")
        for record in curation["records"]:
            key = record["requirement"]
            identity = key, "curated:" + record["source"]
            source = record["public_source"]
            if (key not in valid_ids or record['source'] in seen_sources or identity in witnessed or record["execution_credit"] is not False
                    or record["status"] != "accept_defensive_context"):
                raise Blocked("systematic_coverage_unreviewed_curation_link")
            raw = pinned(root,source["path"],source["text_sha256"]).decode().splitlines()
            if not 1 <= record["line"] <= len(raw) or record["quote"] not in raw[record["line"]-1]:
                raise Blocked("systematic_coverage_curation_quote_changed")
            witnessed.add(identity)
            seen_sources.add(record['source'])
            eligible[record['source_attribution']] += 1
            links[key].append({"record":identity[1],"incident":record["incident"],"title":record["title"],
                               "obligation":key,"environment":[record["environment"]],
                               "attribution":record["source_attribution"],"scope":"defensive_context",
                               "guarantee":record["guarantee"],"assumptions":[record["assumption"]],
                               "regression_principle":record["regression"],"sources":[source["url"]]})
    reviewed = document(root,BREADTH_DISPOSITIONS)
    settlement_review = document(root,RESERVE_HISTORY_DISPOSITIONS)
    return ({"reviewed_source_records":sum(eligible.values()),"attributions":dict(eligible),
             "new_curation_context_records":len(seen_sources),
             "latest_batch_source_records_screened":reviewed["source_records_screened"],
             "latest_batch_separately_entailment_reviewed":reviewed["separately_entailment_reviewed"],
             "latest_batch_context_accepted":reviewed["accepted"],
             "settlement_addendum":{"screened":settlement_review["screened"],
                 "accepted":settlement_review["accepted"],
                 "incident_contexts":settlement_review["distinct_incident_contexts"],
                 "architecture_contexts":settlement_review["architecture_references"]},
             "crosswalk_links":len(witnessed),"linked_source_records":len({source for _,source in witnessed}),
             "verification_credit_from_history":0}, links)


def runtime_state(row):
    tier = row.get("evidence_tier")
    if tier:
        return {
            "raw_runtime_regrade":"bounded_runtime", "source_build_and_local_runtime":"bounded_runtime",
            "runtime_and_abstract_proof":"bounded_runtime", "bounded_candidate_runtime":"bounded_runtime",
            "abstract_mathematical_model":"model_only", "defensive_context_only":"defensive_context_only",
        }[tier]
    policy = row["evidence"]
    if policy["typed_runtime"] or policy["catalog_runtime"]:
        return "bounded_runtime"
    if (policy["current_criterion"] or {}).get("current_decision") == "accepted_bounded":
        return "separate_bounded_adjudication"
    if policy["typed_other"] or policy["catalog_other"]:
        return "other_recorded_evidence"
    if policy["typed_model"] or policy["catalog_mathematical_or_abstract"]:
        return "model_only"
    methods = set(row["adapter_availability"])
    if methods and methods <= {"slither","pashov","semgrep","staticcheck","clippy","solc"}:
        return "static_or_compiler_availability_only"
    if methods or row["validated_methods"]:
        return "method_available_without_runtime"
    return "no_executable_method_recorded"


def make(root, requirement=None, area=None, summary=False, needs_runtime=False):
    catalog = document(root, CATALOG)
    overlay = document(root, OVERLAY)
    publication = document(root, REGISTER)
    for pin in (*overlay["acceptances"],overlay["prior_publication"]):
        pinned(root,pin["path"],pin["sha256"])
    prior = {row["id"]:row for row in catalog["requirements"]}
    revised = {row["criterion"]["id"]:row for row in overlay["records"]}
    rows = publication["records"]
    extensions = document(root,EXTENSIONS)["records"] + document(root,ADDITIONAL_EXTENSIONS)["records"]
    narrowed_evidence = defaultdict(list)
    registered_ids = {row["id"] for row in rows}
    followups = document(root,RESERVE_FOLLOWUPS)["records"]
    for record in followups:
        for reference in (*record["evidence"],*record["inputs"]):
            pinned(root,reference["path"],reference["sha256"])
    for record in extensions + followups:
        advances = record.get("advances",{})
        if not advances.keys() <= registered_ids:
            raise Blocked("unknown_requirement_followup")
        for requirement_id, scope in advances.items():
            narrowed_evidence[requirement_id].append(
                {"record":record["id"],"scope":scope,"evidence_tier":record["evidence_tier"]})

    valid_ids = {row["id"] for row in rows + extensions}
    totals, history = historical(root, valid_ids)
    inventory = engine_results.describe(root)
    selected = []
    for row in rows:
        ident = row["id"]
        if ((requirement is not None and ident != requirement)
                or (area is not None and row["area"] != area)):
            continue
        local = prior.get(ident.removeprefix("LOCAL-")) if ident.startswith("LOCAL-") else None
        update = revised.get(local["id"]) if local else None
        methods = (local or {}).get("available_methods", []) + [
            method["engine"] for method in row["integrated_methods"] if "engine" in method]
        adapters = {name: {key: inventory[name][key] for key in ("status","availability_basis","shared_components")}
                    for name in sorted(set(methods) & inventory.keys())}
        selected.append({
            "id":ident,"area":row["area"],"scope":row["scope"],"guarantee":row["security_guarantee"],
            "protocol_families":row["protocol_families"],"environments":row["implementation_environments"],
            "assumptions":row["assumptions"],"limitations":row["limitations"],
            "unsupported":row["unsupported_functionality"],"adapter_availability":adapters,
            "validated_methods":row["integrated_methods"],"historical":history[ident],
            "evidence":{"register_stage":row["stage_name"],
                        "narrowed_implementation_followups":narrowed_evidence[ident],
                        "typed_runtime":row["implementation_evidence"],
                        "typed_model":row["abstract_model_support"],
                        "typed_grade":row["independently_graded_evidence"],
                        "typed_other":row["other_evidence"],
                        "catalog_runtime":(local or {}).get("implementation"),
                        "catalog_mathematical_or_abstract":(local or {}).get("abstract_model"),
                        "catalog_other":(local or {}).get("other_evidence"),
                        "catalog_separate_benchmark":(local or {}).get("benchmark_checks",{}),
                        "original_bounded_status":(local or {}).get("operational_evidence"),
                        "current_criterion":update,
                        "executable_artifact_recorded":bool(row["implementation_evidence"] or (local or {}).get("implementation")
                                                           or (local or {}).get("other_evidence"))}
        })
    if len({record["id"] for record in extensions}) != len(extensions):
        raise Blocked("duplicate_coverage_extension")
    if area is None:
        for record in extensions:
            if requirement is not None and record["id"] != requirement:
                continue
            for reference in (*record["evidence"],*record["inputs"]):
                pinned(root,reference["path"],reference["sha256"])
            selected.append({**record,"historical":history[record["id"]]})
    for row in selected:
        row["runtime_status"] = runtime_state(row)
    if requirement is not None and not selected:
        raise Blocked("unknown_systematic_requirement")
    if needs_runtime:
        selected = [row for row in selected if row["runtime_status"] != "bounded_runtime"]
    return {"schema":1,"catalog":{"original_obligations":catalog["total"],
                                  "original_bounded":catalog["bounded_anchors"],
                                  "later_bounded_adjudications":overlay["new_bounded_adjudications"],
                                  "still_open":overlay["still_open"],
                                  "registered_conditions":len(rows),
                                  "additional_bounded_requirements":len(extensions),
                                  "wider_taxonomy":publication["wider_taxonomy_requirements"]},
            "inventory":{"configured_adapters":len(inventory),
                         "availability_is_execution_evidence":False},
            "archive":archive(root),"historical":totals,
            "selected_count":len(selected),"runtime_status_counts":dict(Counter(row["runtime_status"] for row in selected)),
            "records":[] if summary else selected,"input_pins":PINS,
            "network":False,"limits":["Coverage tiers describe individually bounded observations.",
                                     "Archive identity, adapter availability and operational evidence are separate."]}
