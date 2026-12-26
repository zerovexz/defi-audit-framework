"""Review a proposed reserve-routing change under a one-request provider plan."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessment
import evidence_assurance as assurance
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
import live_review as live
import phase26_evidence as evidence
from phase2 import Queue
from providers import ProviderError


PROFILES = {role: dict(profile, account="phase26-reserve-design-" + role, max_requests=1)
            for role, profile in assurance.ROLES.items()}
PEER = "research/phase26_worker_review.json"
SCHEMA = {
    "routing_decision": {"type": "string", "enum": ["accept", "reject", "insufficient_evidence"]},
    "maximum_without_arc": {"type": "integer", "minimum": 0, "maximum": 1000},
    "unfunded_demand": {"type": "integer", "minimum": 0, "maximum": 1000},
    "integer_obligation": {"type": "string", "enum": ["machine_bounds", "already_established", "irrelevant"]},
    "progress_obligation": {"type": "string", "enum": ["separate_liveness", "already_established", "irrelevant"]},
}


def packet(root, read_job, role):
    keys = ("ortools", "why3", "quint")
    rubric = evidence.labels(root)
    tools = {name: evidence.observation(name, read_job) for name in keys}
    if not all(all(evidence.compare(name, tools[name], rubric[name]).values()) for name in keys):
        raise Blocked
    raw = bounded_read(local_path(root, "fixtures/engine-expansion/reserve-flow.json"), 8192)
    if hashlib.sha256(raw).hexdigest() != tools["ortools"]["specification_sha256"]:
        raise Blocked
    model = json.loads(raw)
    task = {
        "role": role,
        "change": "Remove the edge from supplier 0 to claimant 3 while promising every claimant their full demand.",
        "routing_model": {"supply": model["supply"], "edges_and_costs": model["edges"],
                          "base_capacities": model["profiles"]["base"], "base": tools["ortools"]["checks"][0]["observed"]},
        "formal_scope": "The WhyML reserve loop was verified using mathematical integers and nonnegative preconditions.",
        "state_scope": {"sample": tools["quint"]["checks"][0],
                        "measure": "sampled safety conditions in a local model. No temporal proof is present."},
    }
    if role == "primary":
        worker = json.loads(bounded_read(local_path(root, PEER), 8192))
        if worker.get("status") == "reviewed" and worker.get("schema_valid") is True:
            task["worker_advisory"] = worker["response"]
        elif worker.get("status") == "incomplete" and worker.get("role") == "worker":
            task["worker_status"] = "unavailable"
        else:
            raise Blocked
    return dict(task, id=live.digest(task)[:16])


def plan_for(task):
    role = task["role"]
    profile = PROFILES[role]
    instruction = (
        "Independently review this fixed reserve-routing change. Determine the maximum funding of claimant 3 after "
        "removing the named edge and its unfunded demand. Assess evidence still needed to use bounded machine "
        "integers and to claim eventual settlement. Review the supplied worker advisory if present. "
        "Output only JSON with id and exactly these fields and allowed values: " + json.dumps(SCHEMA, sort_keys=True)
    )
    schema = {"type": "object", "required": ["id", *SCHEMA], "additionalProperties": False,
              "properties": {"id": {"type": "string"}, **SCHEMA}}
    request = {"model": profile["model"], "max_tokens": profile["output_limit"],
               "messages": [{"role": "system", "content": instruction},
                            {"role": "user", "content": live.canonical(task).decode("ascii")}]}
    if role == "primary":
        request.update(stream=True, reasoning_effort="high")
    else:
        request.update(reasoning_effort="none", response_format={"type": "json_schema", "json_schema": {
            "name": "phase26_reserve_change", "strict": True, "schema": schema}})
    body = live.canonical(request)
    reserve = live.reservation(profile) if role == "worker" else None
    if len(body) + 1024 > profile["input_limit"]:
        raise ProviderError("input_limit")
    plan = {"scope": "one redacted reserve design review", "role": role, "model": profile["model"],
            "endpoint": profile["endpoint"], "request_sha256": hashlib.sha256(body).hexdigest(),
            "policy_sha256": live.digest(profile),
            "transport_sha256": [hashlib.sha256(Path(path).read_bytes()).hexdigest()
                                 for path in (live.__file__, live.chat_stream.__file__, assurance.__file__)],
            "local_evidence_sha256": [evidence.BINDINGS[key][2] for key in ("ortools", "why3", "quint")],
            "calls": [{"role": role, "reserved_microusd": reserve if reserve is not None else 0}],
            "maximum_reserved_microusd": reserve,
            "charge_policy": "known_rate_reservation" if role == "worker" else "provider_rates_unverified_approve_one_request"}
    return dict(plan, approval_sha256=live.digest(plan)), body


def grade(task, reply, _):
    if type(reply) is not dict or set(reply) != {"id", *SCHEMA} or reply["id"] != task["id"]:
        raise ProviderError("invalid_reserve_review")
    parsed = {key: reply[key] for key in SCHEMA}
    for key, rule in SCHEMA.items():
        value = parsed[key]
        if ("enum" in rule and value not in rule["enum"]
                or rule["type"] == "integer" and (type(value) is not int or not 0 <= value <= 1000)):
            raise ProviderError("invalid_reserve_review")
    model = task["routing_model"]
    remaining = sum(cap for (supplier, claimant, _), cap in zip(model["edges_and_costs"], model["base_capacities"], strict=True)
                    if claimant == 3 and supplier != 0)
    shortage = max(-model["supply"][3] - remaining, 0)
    if (remaining, shortage) != (4, 1):
        raise ProviderError("reserve_design_evidence_changed")
    target = {"routing_decision": "reject", "maximum_without_arc": remaining, "unfunded_demand": shortage,
              "integer_obligation": "machine_bounds", "progress_obligation": "separate_liveness"}
    matches = {key: parsed[key] == expected for key, expected in target.items()}
    peer = task.get("worker_advisory", {})
    return {"schema_valid": True, "checks": matches, "response": parsed, "matched": sum(matches.values()),
            "worker_disagreements": [key for key, value in peer.items() if parsed[key] != value],
            "operator_adjudication": "pending"}


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "live"))
    parser.add_argument("--role", required=True, choices=PROFILES)
    parser.add_argument("--approve-plan")
    parser.add_argument("--accept-unknown-primary-charge", action="store_true")
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            task = packet(ROOT, lambda job: assessment.report(queue, job), args.role)
        result = (plan_for(task)[0] if args.mode == "plan" else
                  assurance.run(ROOT, task, None, args.approve_plan, profiles=PROFILES, planner=plan_for,
                                grader=grade, unknown_primary=args.accept_unknown_primary_charge))
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get("status") == "incomplete" else 0
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
    except (Blocked, KeyError, TypeError, ValueError, OSError, sqlite3.Error):
        print('{"status":"blocked","code":"local_reserve_evidence_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
