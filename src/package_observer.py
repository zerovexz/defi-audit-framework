"""Draft observation-only Solidity recorders and explicit typed specifications."""
from collections import defaultdict
from hashlib import sha256
import re

from foundation import Blocked, bounded_read, local_path
import ingestion
import package_intake
import package_preparation as preparation
import specification_authoring
import verification

PATH = re.compile(r"specifications/intake/[a-z][a-z0-9-]{0,39}\.json")
IDENT = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,47}")
SIGNATURE = re.compile(r"([A-Za-z][A-Za-z0-9_]{0,47})\((uint256(?:,uint256){0,3})?\)")
ENTRY = re.compile(r"contracts/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.sol")

HINTS = {
    "cash-receipt": ("temporary-liquidity-close", "Measure both custody deltas and an actual repayment credit."),
    "keeper": ("signed-accounting", "Measure the designated beneficiary and at least one other account."),
    "quote": ("oracle-source-validation", "Bind an approved observation source and round. Treat market accuracy separately."),
}


def call(signature, args):
    match = SIGNATURE.fullmatch(signature) if isinstance(signature, str) else None
    if not match or type(args) is not list:
        raise Blocked("observer_fixed_signature_required")
    width = len(match[2].split(",")) if match[2] else 0
    if len(args) != width or any(not verification.number(value,2**64) for value in args):
        raise Blocked("observer_call_arguments")
    suffix = "".join(f", uint256({value})" for value in args)
    return f'abi.encodeWithSignature("{signature}"{suffix})'


def bounded_name(value, pattern, error):
    if not verification.matches(pattern,value):
        raise Blocked(error)
    return value


def recorder(request, readings):
    contract = bounded_name(request["contract"],IDENT,"observer_contract")
    entry = bounded_name(request["entry"],ENTRY,"observer_entry")
    targets = request["targets"]
    if (type(targets) is not dict or len(targets)>4 or "main" in targets
            or any(not verification.matches(IDENT,name) for name in targets)):
        raise Blocked("observer_target_alias")
    aliases = {"main":"address(book)", **{key:f"component{index}" for index,key in enumerate(sorted(targets))}}
    target_lines = [f"        address {aliases[name]} = address(uint160(read(address(book), {call(targets[name],[])})));"
                    for name in sorted(targets)]

    actions = request["steps"]
    if type(actions) is not list or not 1<=len(actions)<=24:
        raise Blocked("observer_step_count")
    steps = {}
    for step in actions:
        verification.fields(step,("id","method","args"))
        key = bounded_name(step["id"],verification.NAME,"observer_step")
        if key=="opening" or key in steps:
            raise Blocked("observer_step_identity")
        steps[key]=call(step["method"],step["args"])

    instructions=defaultdict(list)
    outcomes=set()
    for row in readings:
        place=row["at"]
        if place not in steps and place!="opening":
            raise Blocked("observer_unknown_step")
        if row["method"] is None:
            if (place=="opening" or place in outcomes or row["target"]!="main"
                    or row["args"] or row["unit"]!="status" or not verification.number(row["expected"],2)):
                raise Blocked("observer_outcome_binding")
            outcomes.add(place)
            expr=f"ok{list(steps).index(place)} ? 1 : 0"
        else:
            expr=f"read({aliases[row['target']]}, {call(row['method'],row['args'])})"
        instructions[place].append(f"        emit Observation(++row, {expr}, 0, 0, 0);")
    if outcomes!=steps.keys():
        raise Blocked("observer_step_outcome_missing")
    commands=list(instructions["opening"])
    for index,(key,wire) in enumerate(steps.items()):
        commands.append(f"        (bool ok{index},) = address(book).call({wire});")
        commands.extend(instructions[key])
    return f"""// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {{{contract}}} from "../{entry}";

contract GeneratedObserver {{
    event Observation(uint256 row, uint256 value, uint256 aux, uint256 c, uint256 d);
    function read(address target, bytes memory data) private view returns (uint256 observed) {{
        (bool ok, bytes memory output) = target.staticcall(data);
        require(ok && output.length == 32);
        observed = abi.decode(output, (uint256));
    }}
    function test_RecordObservations() external {{
        {contract} book = new {contract}();
        uint256 row;
{chr(10).join(target_lines+commands)}
    }}
}}
"""


def interface(root, request, pin):
    readings=request["observations"]
    if type(readings) is not list or not 1<=len(readings)<=64:
        raise Blocked("observer_measurement_bound")
    ordered = ["opening",*(row["id"] for row in request["steps"])]
    if any(row["at"] not in ordered for row in readings):
        raise Blocked("observer_unknown_step")
    readings=sorted(readings,key=lambda row:ordered.index(row["at"]))
    facts={}
    checks=[]
    for index,row in enumerate(readings,1):
        verification.fields(row,("name","at","target","method","args","unit","expected","requirement"))
        name=bounded_name(row["name"],verification.NAME,"observer_measurement_name")
        if name in facts or row["target"] not in request["targets"].keys()|{"main"}:
            raise Blocked("observer_measurement_binding")
        unit=bounded_name(row["unit"],verification.NAME,"observer_unit")
        facts[name]={"property":f"OBS-{index:02}","unit":unit,"origin":"independent_reference"}
        if row["expected"] is not None:
            checks.append({"id":name,"requirement":row["requirement"],"purpose":"assessment",
                           "assumptions":request["assumptions"],"limit":request["scope"],"when":None,
                           "assert":{"left":{"fact":name},"relation":"equal",
                                     "right":{"value":row["expected"],"unit":unit}}})
    for relation in request["relations"]:
        verification.fields(relation,("template","name","requirement","unit","facts","total"))
        generated=specification_authoring.create(root,relation["template"],relation["name"],
            relation["requirement"],relation["unit"],relation["facts"],relation["total"],
            request["assumptions"],request["scope"])
        if any(facts.get(name,{}).get("unit")!=row["unit"]
               for name,row in generated["required_measurements"].items()):
            raise Blocked("observer_relation_unit_binding")
        checks.append(generated["check"])
    policy={"schema":1,"description":request["scope"],"route":"solidity",
            "provenance":f"Explicit reviewed candidate observations and expectations {pin}.",
            "recording_order":list(facts),"measurements":facts,"checks":checks}
    preparation.draft_plan(root,{"alias":"package","project":request["name"],"route":"solidity"},
                           policy,"0"*64,"0"*64)
    return policy, readings


def draft(root, path, pin, *, write_pin=None):
    request=preparation.pinned(root,path,pin,PATH)
    verification.fields(request,("schema","name","source","entry","contract","targets","steps",
                                  "observations","relations","assumptions","scope","hints","policy"))
    name=bounded_name(request["name"],verification.NAME,"observer_name")
    if (type(request["schema"]) is not int or request["schema"]!=1 or len(name)>40
            or request["source"]!=f"assessments/{name}" or not verification.description(request["assumptions"])
            or not verification.description(request["scope"])):
        raise Blocked("observer_request_scope")
    verification.fields(request["policy"],("path","sha256"))
    approved_policy=request["policy"]
    if (not re.fullmatch(r"specifications/financial/[a-z0-9-]+\.md",approved_policy["path"])
            or sha256(bounded_read(local_path(root,approved_policy["path"]),65536)).hexdigest()!=approved_policy["sha256"]):
        raise Blocked("observer_reviewed_policy_binding")
    if (type(request["hints"]) is not list or len(request["hints"])>len(HINTS)
            or any(hint not in HINTS for hint in request["hints"])):
        raise Blocked("observer_unknown_applicability_hint")
    directory=ingestion.repository_path(root,request["source"])
    inventory=ingestion.inventory(root,request["source"])
    hashes=inventory["file_sha256"]
    sources=[source for source in inventory["sources"] if ENTRY.fullmatch(source)]
    selected=package_intake.selected_sources(directory,sources,None,[request["entry"]],hashes)
    policy,rows=interface(root,request,pin)
    body=recorder(request,rows).encode("ascii")
    interface_path=f"specifications/interfaces/{name}.json"
    recorder_path="checks/GeneratedObserver.t.sol"
    preview={"schema":1,"authoring_input":{"path":path,"sha256":pin},"source":request["source"],
             "source_closure":{entry:hashes[entry] for entry in selected},
             "excluded_solidity_sources":sorted(set(sources)-set(selected)),
             "recorder":{"path":f"{request['source']}/{recorder_path}","sha256":sha256(body).hexdigest(),
                         "lines":len(body.splitlines())},
             "interface":{"path":interface_path,"sha256":sha256(preparation.encoded(policy)).hexdigest(),
                          "measurements":len(rows),"checks":len(policy["checks"])},
             "advisory":[{"requirement":HINTS[key][0],"suggestion":HINTS[key][1]} for key in request["hints"]],
             "execution_performed":False,"network":False}
    digest=verification.assessment_digest(preview)
    preview["preview_sha256"]=digest
    if write_pin is None:
        return preview
    if write_pin!=digest:
        raise Blocked("observer_preview_changed")
    target=local_path(root,preview["recorder"]["path"])
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if bounded_read(target,256<<10)!=body:
            raise Blocked("observer_existing_recorder_differs")
    else:
        with target.open("xb") as stream:
            stream.write(body)
    interface_pin=preparation.put(root,interface_path,policy)
    recipe=package_intake.draft(root,request["source"],name,interface_path,interface_pin,
                                recorder_path,True,entries=[request["entry"]])
    return {**preview,"recipe":{"path":recipe["path"],"sha256":recipe["sha256"]}}
