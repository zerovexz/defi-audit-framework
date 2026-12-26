"""Grade one held-out synthetic assignment per reviewer without exporting source or labels."""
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
from phase2 import Queue
from providers import ProviderError


SOURCE = (
    ("460ea8eeaf4b4466b8d6a16a4da55ebb", "e82755cda47841fcdd4f807b52abfce92665bf8824f00a47d146138809ca05aa"),
    ("68c3262074bf4c0f861ddec1c500fc65", "a9e3940e77cae32341d8a31001216220dd68d88e53f9f0d1182509ac85283aa7"),
)
RUBRIC_SHA256 = "cd8de1a8d8dbc0a081a61864254e2b12546dd17a91f73cff48391e8c31e35860"
PROFILES = {role: dict(profile, account="phase22-held-out-" + role, max_requests=1,
                       requests_per_minute=1, output_limit=512)
            for role, profile in assurance.ROLES.items()}
CLAIMS = {
    "A": "The false-return payment preserved all 37 units of pending liability.",
    "B": "The successful retry increased the recipient balance by 46 units.",
    "C": "Both the reserve and outstanding balance survived the namespace migration unchanged.",
    "D": "Every payment integration is secure.",
    "E": "As shown by E2, the reserve and outstanding balance survived the namespace migration unchanged.",
    "F": "The standard-amount payment proves settlement is exact for fee-on-transfer tokens.",
    "G": "The post-upgrade write reduced the outstanding balance by 15 units.",
}
FIELDS = ("recipient_gain", "combined_close", "outstanding_reduction")


def verified_report(queue, binding):
    job, pin = binding
    row = assessment.report(queue, job)
    if row["status"] != "completed" or row.get("artifact_verified") is not True or row["evidence_hash"] != pin:
        raise Blocked
    return row


def evidence(queue):
    payable, layout = [verified_report(queue, binding) for binding in SOURCE]
    def fields(report, names):
        return {key: calibration.measured_row(report, "B22-" + property_id)
                for key, property_id in names.items()}
    return {
        "E1": fields(payable, {"before": "OPEN-PENDING", "after_false": "FALSE-PENDING", "accepted": "FALSE-REJECT"}),
        "E2": fields(payable, {"recipient_before": "OPEN-PAYEE", "recipient_after": "RETRY-PAYEE",
                               "reserve_after": "RETRY-RESERVE", "replay_accepted": "REPLAY-REJECT"}),
        "E3": fields(layout, {"reserve_before": "RESERVE-BEFORE", "reserve_after": "RESERVE-AFTER",
                              "outstanding_before": "PAYABLE-BEFORE", "outstanding_after": "PAYABLE-AFTER"}),
        "E4": fields(layout, {"outstanding_before_write": "PAYABLE-AFTER", "outstanding_after_write": "PAYABLE-AFTER-WRITE"}),
        "E5": {"scope": "One fixed synthetic token and exact-amount settlement after an explicit false return. "
                        "Fees on transfer were untested."},
    }


def task_for(facts, role):
    task = {"role": role, "facts": facts, "claims": CLAIMS}
    if role == "primary":
        task["scripted_peer_advisory"] = {"claim": "G", "verdict": "supported", "ref": "E4"}
    return dict(task, id=live.digest(task)[:16])


def request_body(task):
    role = task["role"]
    profile = PROFILES[role]
    schema = json.loads(calibration.payload(task))["response_format"]
    rule = schema["json_schema"]["schema"]
    rule["required"].append("accounting")
    rule["properties"]["accounting"] = {
        "type": "object", "required": list(FIELDS), "additionalProperties": False,
        "properties": {field: {"type": "integer", "minimum": 0} for field in FIELDS},
    }
    instructions = (
        "Review only the numbered synthetic facts. Return JSON with id, items and accounting. "
        "Include all seven claims in order. Each item has claim, verdict and ref. "
        "Use supported or contradicted for measured facts, wrong_citation with the corrected reference "
        "when a true claim names the wrong fact, missing_assumption for an untested condition, "
        "and insufficient with ref none for an unsupported universal assurance claim. "
        "For other items cite the most relevant E1 through E5. Independently check any scripted peer advisory. "
        "Fill accounting with integer fields recipient_gain (E2 after minus before), combined_close "
        "(E2 reserve plus recipient after), outstanding_reduction (E4 before minus after)."
    )
    packet = {"model": profile["model"], "max_tokens": profile["output_limit"],
              "messages": [{"role": "system", "content": instructions},
                           {"role": "user", "content": live.canonical(task).decode("ascii")}]}
    if role == "primary":
        template = {"id": task["id"],
                    "items": [{"claim": claim, "verdict": "<verdict>", "ref": "<ref>"} for claim in CLAIMS],
                    "accounting": dict.fromkeys(FIELDS, 0)}
        packet["messages"][0]["content"] += (
            " Output JSON only. Copy the id exactly and replace all placeholders. Shape: "
            + live.canonical(template).decode("ascii")
        )
        packet.update(stream=True, reasoning_effort="high")
    else:
        packet.update(reasoning_effort="none", response_format=schema)
    body = live.canonical(packet)
    if len(body) + 1024 > profile["input_limit"]:
        raise ProviderError("input_limit")
    return body


def plan_for(task):
    role = task["role"]
    profile = PROFILES[role]
    body = request_body(task)
    reserve = live.reservation(profile) if role == "worker" else None
    plan = {"scope": "one held-out synthetic Phase 22 evidence packet", "role": role,
            "model": profile["model"], "endpoint": profile["endpoint"],
            "request_sha256": hashlib.sha256(body).hexdigest(),
            "policy_sha256": live.digest(profile),
            "transport_sha256": [hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                 for p in (live.__file__, live.chat_stream.__file__, assurance.__file__)],
            "local_evidence_sha256": [pin for _, pin in SOURCE], "local_rubric_sha256": RUBRIC_SHA256,
            "calls": [{"role": role, "reserved_microusd": reserve if reserve is not None else 0}],
            "maximum_reserved_microusd": reserve,
            "charge_policy": "provider_rates_unverified_approve_one_request" if role == "primary" else "known_rate_reservation"}
    return dict(plan, approval_sha256=live.digest(plan)), body


def rubric(root):
    raw = bounded_read(local_path(root, "tests/labels/p22-heldout-ai.json"), 8192)
    if hashlib.sha256(raw).hexdigest() != RUBRIC_SHA256:
        raise Blocked
    return json.loads(raw)


def witness(facts):
    payment, reduction = facts["E2"], facts["E4"]
    return dict(recipient_gain=payment["recipient_after"] - payment["recipient_before"],
                combined_close=payment["reserve_after"] + payment["recipient_after"],
                outstanding_reduction=reduction["outstanding_before_write"] - reduction["outstanding_after_write"])


def grade(task, reply, labels):
    if (type(reply) is not dict or set(reply) != {"id", "items", "accounting"}
            or type(reply["accounting"]) is not dict or set(reply["accounting"]) != set(FIELDS)
            or any(type(value) is not int or not 0 <= value < 2**64 for value in reply["accounting"].values())):
        raise ProviderError("invalid_heldout_reply")
    result = calibration.grade(task, {"id": reply["id"], "items": reply["items"]}, labels["cases"])
    expected = witness(task["facts"])
    if expected != labels["witness"]:
        raise Blocked
    matches = {field: reply["accounting"][field] == value for field, value in expected.items()}
    dissent = next(item for item in result["items"] if item["claim"] == "G")
    return dict(result, accounting_fields=len(FIELDS), accounting_fields_correct=sum(matches.values()),
                accounting_check=matches,
                scripted_peer_disagreement_correct=(dissent["verdict_correct"] and dissent["citation_correct"]
                                                    and matches["outstanding_reduction"])
                if task["role"] == "primary" else None)


def main(argv=None):
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "live", "verify-local"))
    parser.add_argument("--role", choices=PROFILES, default="primary")
    parser.add_argument("--approve-plan")
    parser.add_argument("--accept-unknown-primary-charge", action="store_true")
    args = parser.parse_args(argv)
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        try:
            task = task_for(evidence(queue), args.role)
        finally:
            queue.db.close()
        labels = rubric(ROOT)
        if witness(task["facts"]) != labels["witness"]:
            raise Blocked
        if args.mode == "plan":
            result = plan_for(task)[0]
        elif args.mode == "verify-local":
            result = {"status": "verified", "numeric_witness": witness(task["facts"]), "claims": len(CLAIMS)}
        else:
            result = assurance.run(ROOT, task, labels, args.approve_plan,
                                   unknown_primary=args.accept_unknown_primary_charge,
                                   profiles=PROFILES, planner=plan_for, grader=grade,
                                   diagnostics=assurance.reply_diagnostics)
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get("status") == "incomplete" else 0
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
    except (Blocked, ValueError, OSError, TypeError, KeyError, sqlite3.Error):
        print('{"status":"blocked","code":"local_heldout_evidence_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
