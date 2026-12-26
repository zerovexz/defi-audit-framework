"""Independently verify one fixed live review packet per provider role."""
import hashlib
import hmac
import json
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_calibration as calibration
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
import live_review as live
from phase2 import Queue
from provider_credentials import BOONGLE_SLOT, provider_secrets
from provider_probe import ENDPOINT, HOST, MODEL
from providers import ProviderError


ROLES = {
    "primary": {"endpoint": ENDPOINT, "credential_origin": HOST, "model": MODEL, "api": "chat",
                "account": "phase20-evidence-primary", "concurrency": 1, "max_requests": 3,
                "requests_per_minute": 1, "budget_micros": 0, "input_limit": 8192, "output_limit": 512},
    "worker": dict(calibration.PROFILE, input_limit=5120),
}
SLOTS = {"primary": BOONGLE_SLOT, "worker": calibration.SLOT}
FIELDS = ("priced_reserve_increase", "gross_custody_increase", "fee", "gross_custody_close")


def accounting_reference(fact):
    opening, supplied = fact["opening_custody"], fact["gross_input"]
    fee, custody, reserve = fact["fee"], fact["gross_custody"], fact["pricing_reserve"]
    priced_increase = reserve - opening
    gross_increase = custody - opening
    if priced_increase + fee != supplied or gross_increase != supplied:
        raise Blocked
    return dict(zip(FIELDS, (priced_increase, gross_increase, fee, custody), strict=True))


def task_for(facts, role):
    task = calibration.packet(facts)
    task["role"] = role
    if role == "primary":
        task["earlier_worker_advisory"] = {"claim": "G", "verdict": "supported", "ref": "E5"}
    task["id"] = live.digest(task)[:16]
    return task


def request_body(task):
    role = task["role"]
    profile = ROLES[role]
    original = json.loads(calibration.payload(task))
    schema = original["response_format"]["json_schema"]["schema"]
    schema["required"].append("accounting")
    schema["properties"]["accounting"] = {
        "type": "object", "required": list(FIELDS), "additionalProperties": False,
        "properties": {field: {"type": "integer", "minimum": 0} for field in FIELDS},
    }
    instructions = (
        "Review the supplied synthetic facts independently. Return a JSON object with id, items and accounting. "
        "Items contains one object per claim with claim, verdict and ref. Allowed verdicts are "
        "supported, contradicted, insufficient, missing_assumption, wrong_citation and incomplete. Use the best "
        "fact ID, or none if no fact is relevant. Correct an explicitly wrong citation. Use incomplete when "
        "a failed scan produced no sound result. In accounting report four integer fields from fact E5: "
        + ", ".join(FIELDS) + ". Calculate increases by subtracting opening custody from each closing ledger. "
        "Compare the specific ledger named in a claim to the recorded measurement and account for the fee. "
        "An earlier worker advisory is an unverified claim. Check it against the original data. Output JSON only."
    )
    packet = {"model": profile["model"], "max_tokens": profile["output_limit"],
              "messages": [{"role": "system", "content": instructions},
                           {"role": "user", "content": live.canonical(task).decode("ascii")}]}
    if role == "primary":
        template = {"id": task["id"],
                    "items": [{"claim": claim, "verdict": "<verdict>", "ref": "<ref>"} for claim in calibration.CLAIMS],
                    "accounting": {field: 0 for field in FIELDS}}
        packet["messages"][0]["content"] += (
            " Copy the id exactly. Keep all seven claim IDs in order. A ref must be E1, E2, E3, E4, E5, "
            "or the literal string none. Use insufficient for a universal claim with no matching facts and "
            "missing_assumption for a conclusion depending on an untested condition. Fill in the placeholders "
            "and all four numbers. Here is the required shape: " + live.canonical(template).decode("ascii")
        )
        packet.update(stream=True, reasoning_effort="high")
    else:
        packet.update(reasoning_effort="none", response_format=original["response_format"])
    body = live.canonical(packet)
    if len(body) + 1024 > profile["input_limit"]:
        raise ProviderError("input_limit")
    return body


def grade(task, reply, labels):
    if (type(reply) is not dict or set(reply) != {"id", "items", "accounting"}
            or type(reply["accounting"]) is not dict or set(reply["accounting"]) != set(FIELDS)
            or any(type(value) is not int or not 0 <= value < 2**64 for value in reply["accounting"].values())):
        raise ProviderError("invalid_assurance_reply")
    checked = calibration.grade(task, {"id": reply["id"], "items": reply["items"]}, labels)
    reference = accounting_reference(task["facts"]["E5"])
    matches = {key: reply["accounting"][key] == reference[key] for key in FIELDS}
    for item in checked["items"]:
        item["admitted_as_supported"] = (item["verdict"] == "supported"
                                            and item["verdict_correct"] and item["citation_correct"])
        if item["claim"] == "G":
            item["numeric_evidence_verified"] = all(matches.values()) and item["verdict_correct"]
    return dict(checked, accounting_fields_correct=sum(matches.values()), accounting_fields=len(FIELDS),
                accounting_verified=all(matches.values()), accounting_check=matches)


def reply_diagnostics(task, reply):
    if not isinstance(reply, dict):
        return {"object": False}
    items = reply.get("items")
    return {"object": True, "id_matches": reply.get("id") == task["id"],
            "top_level_fields_match": set(reply) == {"id", "items", "accounting"},
            "item_count": len(items) if type(items) is list else None,
            "typed_item_count": sum(type(item) is dict and set(item) == {"claim", "verdict", "ref"}
                                    and item["claim"] in calibration.CLAIMS
                                    and item["verdict"] in calibration.VERDICTS and item["ref"] in calibration.REFS
                                    for item in items if type(item) is dict and isinstance(item.get("claim"), str))
                                    if type(items) is list else None}


def plan_for(task):
    role = task["role"]
    profile = ROLES[role]
    body = request_body(task)
    reserve = live.reservation(profile) if role == "worker" else None
    plan = {"scope": "one fixed synthetic evidence assurance assignment",
            "model": profile["model"], "endpoint": profile["endpoint"], "role": role,
            "request_sha256": hashlib.sha256(body).hexdigest(),
            "policy_sha256": live.digest(profile),
            "transport_sha256": [hashlib.sha256(Path(path).read_bytes()).hexdigest()
                                 for path in (live.__file__, live.chat_stream.__file__)],
            "local_evidence_sha256": [pin for _, pin in calibration.SOURCE],
            "calls": [{"role": role, "reserved_microusd": reserve if reserve is not None else 0}],
            "maximum_reserved_microusd": reserve,
            "charge_policy": "provider_rates_unverified_approve_one_request" if role == "primary" else "known_rate_reservation"}
    return dict(plan, approval_sha256=live.digest(plan)), body


def run(root, task, labels, approval, *, unknown_primary=False, loader=provider_secrets, transport=live.send,
        profiles=ROLES, planner=plan_for, grader=grade, diagnostics=reply_diagnostics):
    role = task["role"]
    profile = profiles[role]
    plan, body = planner(task)
    if not isinstance(approval, str) or not hmac.compare_digest(approval, plan["approval_sha256"]):
        raise ProviderError("approval_mismatch")
    if role == "primary" and not unknown_primary:
        raise ProviderError("unknown_charge_not_authorized")
    slot = SLOTS[role]
    key = loader(local_path(root, "api.env"), [slot]).get(slot)
    if not key:
        raise ProviderError("missing_provider_credential")
    local_path(root, "runs/ai-spend.sqlite3-journal")
    ledger = live.SpendLedger(local_path(root, "runs/ai-spend.sqlite3"))
    began = time.monotonic()
    billing = {}
    counts = None
    reply = None
    try:
        tickets = ledger.admit(plan, approval, {role: profile})
        ticket = tickets[role]
        try:
            ledger.start(ticket, profile)
            reply, counts = transport(profile, key, body, billing=billing)
            if counts[0] > profile["input_limit"] or counts[1] > profile["output_limit"]:
                raise ProviderError("usage_exceeds_reservation")
            result = dict(grader(task, reply, labels), status="reviewed")
            ledger.finish(ticket, "response_received", counts)
        except KeyboardInterrupt:
            ledger.finish(ticket, "cancelled_after_start", counts)
            raise ProviderError("provider_cancelled") from None
        except ProviderError as error:
            counts = counts or getattr(error, "usage", None)
            ledger.finish(ticket, str(error), counts)
            result = {"status": "incomplete", "schema_valid": False, "code": str(error),
                      "http_status": getattr(error, "http_status", None)}
            if str(error) in {"invalid_assurance_reply", "invalid_calibration_reply", "invalid_heldout_reply"}:
                result["reply_shape"] = diagnostics(task, reply)
        finally:
            ledger.discard_unused(tickets)
    finally:
        ledger.db.close()
    receipt = {"provider_reported_cost_usd": None, **billing}
    if counts is not None:
        receipt.update(input_tokens=counts[0], output_tokens=counts[1])
    if role == "worker" and counts is not None:
        receipt["estimated_list_cost_microusd"] = (
            counts[0] * profile["input_micros_per_million"] + counts[1] * profile["output_micros_per_million"]
            + 999999) // 1000000
    return dict(result, **receipt, role=role, source="live_advisory",
                deterministic_evidence_unchanged=True, wall_ms=round((time.monotonic() - began)*1000))


def main(argv=None):
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "live"))
    parser.add_argument("--role", required=True, choices=ROLES)
    parser.add_argument("--approve-plan")
    parser.add_argument("--accept-unknown-primary-charge", action="store_true")
    args = parser.parse_args(argv)
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        try:
            task = task_for(calibration.evidence(queue), args.role)
        finally:
            queue.db.close()
        if args.mode == "plan":
            print(json.dumps(plan_for(task)[0], sort_keys=True))
            return 0
        labels = json.loads(bounded_read(local_path(ROOT, "tests/labels/p19-evidence-controls.json"), 8192))["cases"]
        report = run(ROOT, task, labels, args.approve_plan, unknown_primary=args.accept_unknown_primary_charge)
        print(json.dumps(report, sort_keys=True))
        return 0 if report["status"] == "reviewed" else 2
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
    except (Blocked, ValueError, OSError, TypeError, KeyError, sqlite3.Error):
        print('{"status":"blocked","code":"local_assurance_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
