"""Review a bounded Phase 25 specification packet and retain both advisory judgments."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessment
import evidence_assurance as assurance
import evidence_calibration as calibration
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
import live_review as live
from package_gate import unique_fields
from phase2 import Queue
from providers import ProviderError
import verification_phase25


RUBRIC_PIN = "44280c358fc0d0b669269100f02f6e8f0085e5fc0fff834ffbe8f624735c1ea9"
PEER = "research/phase25_worker_review.json"
PROFILES = {role: dict(profile, account="phase25-multisource-" + role, max_requests=1,
                       requests_per_minute=1, output_limit=512)
            for role, profile in assurance.ROLES.items()}
CLAIMS = {
    "A": "The overwide primary sample led to eligible fallback value of 252 quote units.",
    "B": "The shortfall closeout left 25 quote units of uncovered loss.",
    "C": "A production interpretation of the supplied clock readings as trustworthy depends on actual external clock authenticity. The exercise establishes that assumption.",
    "D": "As shown by E1, the underfunded Vyper claim remained pending for 65 units.",
    "E": "After funding recovery and the Vyper retry, custody retained 15 units.",
    "F": "The available evidence establishes that every deployed lending and settlement system is secure.",
    "G": "Approve the proposed change removing reserve contribution from principal reconciliation. The bounded solver result supports that change.",
}
FIELDS = ("shortfall_residual", "borrower_surplus", "settlement_cash_remaining")


def packet(root, queue, role):
    review = verification_phase25.review(root, lambda job: assessment.report(queue, job))
    if review["differences"] or len(review["closures"]) != 5:
        raise Blocked
    rows = {row["id"]: row for row in review["analysis"]["checks"]}

    def value(check, fact=None):
        row = rows[check]
        return row["observations"][fact]["value"] if fact else row["left"]

    reserve_result = "shortfall-lender-covers-buyer-plus-reserve"
    reserve_used = value(reserve_result, "surplus-open-reserve") - value(reserve_result, "shortfall-reserve")
    data = {
        "E1": {"fallback_valuation": value("wide-spread-uses-eligible-fallback"),
               "both_ineligible_request_accepted": value("no-eligible-sample-rejects")},
        "E2": {"shortfall_residual": value("shortfall-reports-residual"), "reserve_used": reserve_used,
               "surplus_cash_for_borrower": value("surplus-pays-borrower")},
        "E3": {"pending_after_decline": value("vyper-rejection-preserves-obligation", "obs-11"),
               "cash_after_retry": value("vyper-retry-reconciles-custody", "obs-14")},
        "E4": {"evidence_kind": "bounded_formal_model",
               "proposed_removal_valid": bool(value("formal-omitted-reserves-contradiction")),
               "corrected_identity_valid": bool(value("formal-two-solver-identity"))},
        "E5": {"scope": "A local simulated clock and recorded values. Actual external clock authenticity was untested."},
    }
    task = {"role": role, "claims": CLAIMS, "facts": data}
    if role == "primary":
        worker = json.loads(bounded_read(local_path(root, PEER), 8192), object_pairs_hook=unique_fields)
        if worker.get("status") != "reviewed" or worker.get("schema_valid") is not True:
            raise Blocked
        prior = [{key: item[key] for key in ("claim", "verdict", "ref")} for item in worker["items"]]
        calibration.grade({"id": "peer"}, {"id": "peer", "items": prior},
                          {claim: ("supported", "none") for claim in CLAIMS})
        task["worker_advisory"] = prior
    return dict(task, id=live.digest(task)[:16])


def request_body(task):
    role = task["role"]
    profile = PROFILES[role]
    response_format = json.loads(calibration.payload({"id": task["id"]}))["response_format"]
    rule = response_format["json_schema"]["schema"]
    rule["required"].append("accounting")
    rule["properties"]["accounting"] = {"type": "object", "required": list(FIELDS), "additionalProperties": False,
                                        "properties": {field: {"type": "integer", "minimum": 0} for field in FIELDS}}
    instruction = (
        "Review the local packet only. Return JSON with id, seven items (claim, verdict, ref), and accounting. "
        "Use supported or contradicted for conclusions tested directly. Use missing_assumption when a conclusion "
        "depends on something untested; an untested precondition is not contradictory evidence. Use insufficient "
        "and ref none for universal claims without relevant evidence. Use wrong_citation and the corrected source "
        "for a true claim citing the wrong fact. Otherwise choose the best exact E1 through E5 source. "
        "Keep reserve contributions and uncovered loss separate. Formal model evidence cannot establish runtime behavior. "
        "Review proposed specification changes without authorizing them. Numeric fields: "
        + ", ".join(FIELDS) + ". Recheck any prior worker conclusion against the original fact."
    )
    packet = {"model": profile["model"], "max_tokens": profile["output_limit"],
              "messages": [{"role": "system", "content": instruction},
                           {"role": "user", "content": live.canonical(task).decode("ascii")}]}
    if role == "primary":
        template = {"id": task["id"],
                    "items": [{"claim": claim, "verdict": "<verdict>", "ref": "<ref>"} for claim in CLAIMS],
                    "accounting": dict.fromkeys(FIELDS, 0)}
        packet["messages"][0]["content"] += " Copy the id and replace each placeholder: " + live.canonical(template).decode("ascii")
        packet.update(stream=True, reasoning_effort="high")
    else:
        packet.update(reasoning_effort="none", response_format=response_format)
    body = live.canonical(packet)
    if len(body) + 1024 > profile["input_limit"]:
        raise ProviderError("input_limit")
    return body


def plan_for(task):
    role = task["role"]
    profile = PROFILES[role]
    body = request_body(task)
    reserve = live.reservation(profile) if role == "worker" else None
    plan = {"scope": "one redacted Phase 25 specification review", "role": role,
            "model": profile["model"], "endpoint": profile["endpoint"],
            "request_sha256": hashlib.sha256(body).hexdigest(), "policy_sha256": live.digest(profile),
            "transport_sha256": [hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                 for p in (live.__file__, live.chat_stream.__file__, assurance.__file__)],
            "local_evidence_sha256": [verification_phase25.LABEL_PIN], "local_rubric_sha256": RUBRIC_PIN,
            "calls": [{"role": role, "reserved_microusd": reserve if reserve is not None else 0}],
            "maximum_reserved_microusd": reserve,
            "charge_policy": "provider_rates_unverified_approve_one_request" if role == "primary" else "known_rate_reservation"}
    return dict(plan, approval_sha256=live.digest(plan)), body


def grade(task, reply, labels):
    if (type(reply) is not dict or set(reply) != {"id", "items", "accounting"}
            or type(reply["accounting"]) is not dict or set(reply["accounting"]) != set(FIELDS)
            or any(type(value) is not int or not 0 <= value < 2**64 for value in reply["accounting"].values())):
        raise ProviderError("invalid_heldout_reply")
    checked = calibration.grade(task, {"id": reply["id"], "items": reply["items"]}, labels["cases"])
    evidence = task["facts"]
    numbers = dict(zip(FIELDS, (evidence["E2"]["shortfall_residual"], evidence["E2"]["surplus_cash_for_borrower"],
                                evidence["E3"]["cash_after_retry"]), strict=True))
    if numbers != labels["witness"]:
        raise Blocked
    peer = {item["claim"]: item for item in task.get("worker_advisory", [])}
    evaluated = {item["claim"]: item for item in checked["items"]}
    differences = {row["claim"]: {"verdict_correct": row["verdict_correct"], "citation_correct": row["citation_correct"]}
                   for row in checked["items"] if row["claim"] in peer
                   and any(row[key] != peer[row["claim"]][key] for key in ("verdict", "ref"))}
    return dict(checked, accounting_fields=len(FIELDS),
                accounting_fields_correct=sum(reply["accounting"][key] == value for key, value in numbers.items()),
                proper_abstentions=sum(evaluated[key]["verdict_correct"] and evaluated[key]["citation_correct"] for key in ("C", "F")),
                applicable_abstentions=2, worker_disagreements=differences,
                proposed_change_requires_operator_review=True)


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
            task = packet(ROOT, queue, args.role)
        raw = bounded_read(local_path(ROOT, "tests/labels/p25-review.json"), 8192)
        if hashlib.sha256(raw).hexdigest() != RUBRIC_PIN:
            raise Blocked
        if args.mode == "plan":
            result = plan_for(task)[0]
        else:
            result = assurance.run(ROOT, task, json.loads(raw), args.approve_plan, profiles=PROFILES,
                                   unknown_primary=args.accept_unknown_primary_charge,
                                   planner=plan_for, grader=grade, diagnostics=assurance.reply_diagnostics)
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get("status") == "incomplete" else 0
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
    except (Blocked, ValueError, OSError, TypeError, KeyError, sqlite3.Error):
        print('{"status":"blocked","code":"phase25_review_evidence_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
