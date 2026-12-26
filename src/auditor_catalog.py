"""Local engine discovery and reviewed defensive knowledge for the auditor."""
import json
import re

import engine_results
import defensive_knowledge
from foundation import Blocked
import model_scope
import systematic_coverage as coverage

MODEL_NAMES={"circom":"circuit","finite-state":"state-space","native-parity":"parity","upgrades-core":"layout","mpmath":"stress"}
PACKAGE_ENGINES={"solc","forge","slither","fraction","pashov","semgrep","vyper-admitted","native-admitted"}
BENCHMARKS={"echidna":"amm","hypothesis":"erc4626","medusa":"sequence","sympy":"lending"}
FIXED_SYMBOLIC={"halmos","gambit","counterflow"}
TECHNICAL_PIN="b401552d90cb74554dcc9a170b78833c3890dc7c9799e1c0d181ff0abeb4ebea"
EXTRA_HISTORY="research/executable-assurance/curation/42690e7935cb538eef40e1bec7efade7e01566cde4fa660ffbbf2668dd3e31b0/publication.json"


def engines(root,name=None,missing=False):
    catalog=engine_results.describe(root)
    if name is not None and name not in catalog:
        raise Blocked("audit_unknown_engine")
    output={}
    for key,row in sorted(catalog.items()):
        if (name is not None and key!=name) or (missing and row["status"]=="available"):
            continue
        model=MODEL_NAMES.get(key,key)
        routes=[]
        if key in PACKAGE_ENGINES:
            routes.append({"entrypoint":"audit plan / audit run","input":"Approved compatible package recipe and reviewed observation interface.",
                           "behavior":"Selected only when the package route or approved manifest supports the adapter."})
        if model in model_scope.ENGINE_MODULES:
            module=model_scope.ENGINE_MODULES[model]
            if model=="z3" or model=="cvc5":
                module="O"
            selected="circuit --engine circom-proof" if model=="circom-proof" else model
            routes.append({"entrypoint":f"models <project> --module {module} --engine {selected} --preview",
                           "input":"Reviewed local model profile and its pinned inputs.",
                           "behavior":"Preview the scope, then explicitly register and run the same profile."})
        if key in BENCHMARKS:
            routes.append({"entrypoint":f"init <project> --benchmark {BENCHMARKS[key]}",
                           "input":"Existing project-owned benchmark bundle.",
                           "behavior":"After registration use start, status and report for the approved local job."})
        if key in FIXED_SYMBOLIC:
            routes.append({"entrypoint":"python -I -S -B src/phase2.py analyze --control engine-check --run",
                           "input":"Existing pinned educational arithmetic fixture.",
                           "behavior":"Use the fixed educational harness documented in docs/PHASE8_RUNBOOK.md."})
        if not routes:
            routes.append({"entrypoint":"Select the recorded route from docs/USER_RUNBOOK.md engine reference.",
                           "input":"An explicitly reviewed profile with input and compiler pins."})
        output[key]={**row,"environment":"Windows coordinator with existing isolated Linux runtime where required.",
                     "invocation":routes,"output_interpretation":row["limitation"]+
                     " Check the original runtime result, controls and applicable evidence tier."}
    return {"schema":1,"engines":output,"configured":len(catalog),
            "available_by_file_presence":sum(row["status"]=="available" for row in catalog.values()),
            "qualification":"docs/USER_RUNBOOK.md#engine-qualification","network":False}


def history(root, requirements, limit=5):
    if (type(limit) is not int or not 1<=limit<=8 or not 1<=len(requirements)<=32
            or any(not isinstance(key,str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,62}",key) for key in requirements)):
        raise Blocked("audit_history_requirement")
    registered={row["id"]:row for row in coverage.document(root,coverage.REGISTER)["records"]}
    valid_ids=set(registered)
    for path in (coverage.EXTENSIONS,coverage.ADDITIONAL_EXTENSIONS):
        valid_ids.update(row["id"] for row in coverage.document(root,path)["records"])
    _,links=coverage.historical(root,valid_ids)
    _,reviewed,_=defensive_knowledge.load(root)
    base_context={row["id"]:row for row in reviewed}
    # This reviewed technical addendum is separate from the published coverage denominator.
    # It supplies procedure context and never adds execution credit.
    reports = coverage.pinned(root,EXTRA_HISTORY,TECHNICAL_PIN)
    addendum=json.loads(reports)
    if addendum["complete"] is not True or addendum["verification_credit"]!=0:
        raise Blocked("audit_history_addendum")
    for record in addendum["records"]:
        public=record["public_source"]
        raw=coverage.pinned(root,public["path"],public["text_sha256"]).decode().splitlines()
        if (record["requirement"] not in valid_ids or record["execution_credit"] is not False
                or record["status"]!="accept_defensive_context"
                or record["quote"] not in raw[record["line"]-1]):
            raise Blocked("audit_history_context_changed")
        links[record["requirement"]].append({"record":"curated:"+record["source"],"title":record["title"],
          "attribution":record["source_attribution"],"guarantee":record["guarantee"],
          "assumptions":[record["assumption"]],"regression_principle":record["regression"],
          "sources":[public["url"]],"scope":"defensive_context"})
    selected={}
    for requirement in sorted(set(requirements)):
        key="LOCAL-"+requirement
        entry=registered.get(key)
        contexts=[]
        for row in links[key][:limit]:
            base=base_context.get(row["record"])
            if base:
                row={**row,"guarantee":base["failed_guarantee"],"remediation":base["remediation"],
                     "defensive_requirements":base["defensive_requirements"]}
            contexts.append(row)
        selected[requirement]={"status":"reviewed_context_available" if contexts else "no_reviewed_context_link",
                               "root_cause_category":requirement.replace("-"," ") if entry else None,
                               "security_guarantee":entry["security_guarantee"] if entry else None,
                               "reviewed_context":contexts[:limit]}
    return {"schema":1,"requirements":selected,"execution_credit":0,"network":False,
            "basis":"Reviewed source-attributed context by exact local requirement. Historical context does not establish an implementation finding."}
