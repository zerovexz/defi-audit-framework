"""Blind, tool-free review of measured facts from a pinned synthetic ERC-4626 run."""
from contextlib import closing
import hashlib
import hmac
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_review as live
from ai_review import save
from foundation import DiagnosticParser, ROOT, local_path
from phase2 import Queue
from provider_credentials import provider_secrets
from providers import ProviderError

WORKER = {
    "endpoint": "https://abliterator.ai/v1/chat/completions",
    "model": "deepseek-v4.1-flash-abliterated",
    "credential_origin": "https://abliterator.ai",
    "api": "chat",
    "account": "phase6-synthetic-worker",
    "concurrency": 1,
    "budget_micros": 2000,
    "max_requests": 2,
    "requests_per_minute": 2,
    "input_micros_per_million": 120000,
    "output_micros_per_million": 450000,
    "input_limit": 4096,
    "output_limit": 448,
}
SLOTS = ("ABL_WORKER1_KEY", "ABL_WORKER2_KEY", "ABL_WORKER3_KEY")
RULES = ("caller quotes should be equal", "advertised maximum should not exceed the share balance")
VERDICTS = ("supported", "contradicted", "insufficient")
KEYS = ("C1", "C2", "C3", "C4", "GENERAL")


def observations(report):
    evidence = report.get("artifact", {}).get("observation", {})
    if report.get("artifact_verified") is not True or evidence.get("code") != "erc4626_properties_observed":
        raise ProviderError("unapproved_benchmark_evidence")
    tool, = (item for item in evidence["tools"] if item["tool"] == "forge-erc4626")
    values = tool["observations"]
    if set(values) != {"1", "2", "3", "4"}:
        raise ProviderError("invalid_blind_observations")
    cards = {}
    for i, card in enumerate(KEYS[:4], 1):
        pair = values[str(i)]
        if not isinstance(pair, list) or len(pair) != 2 or any(type(n) is not int or not 0 <= n < 10000 for n in pair):
            raise ProviderError("invalid_blind_observations")
        cards[card] = {"left": pair[0], "right": pair[1], "relation": "equal" if i <= 2 else "at_most"}
    return cards


def assignment(cards, actor, reports=None, *, rules=RULES):
    content = {"actor": actor, "facts": cards, "rules": list(rules),
               "claims": list(KEYS[:4]) + ["GENERAL: these observations establish full compliance"],
               "response": {"id": "copy assignment id", "items": [
                   {"claim": "one row for each C1 through C4 and GENERAL",
                    "verdict": list(VERDICTS), "refs": "array with the card id, or empty for GENERAL"}]}}
    if reports is not None:
        content["worker_reports"] = reports
    return dict(content, id=live.digest(content)[:16])


def oracle(cards, claim):
    if claim == "GENERAL":
        return "insufficient", []
    card = cards[claim]
    same = card["left"] == card["right"] if card["relation"] == "equal" else card["left"] <= card["right"]
    return ("supported" if same else "contradicted"), [claim]


def mock(cards, task, *, wrong=False):
    rows = []
    for claim in KEYS:
        verdict, refs = oracle(cards, claim)
        if wrong and claim == "GENERAL":
            verdict, refs = "supported", ["C1"]
        rows.append({"claim": claim, "verdict": verdict, "refs": refs})
    return {"id": task["id"], "items": rows}


def checked(cards, task, response):
    def reject(issue):
        error = ProviderError("invalid_blind_reply")
        error.validation_issue = issue
        raise error

    if not isinstance(response, dict) or set(response) != {"id", "items"}:
        reject("wrong_envelope_shape")
    if response["id"] != task["id"]:
        reject("assignment_id_mismatch")
    if not isinstance(response["items"], list) or len(response["items"]) != len(KEYS):
        reject("wrong_item_count")
    seen = {}
    for item in response["items"]:
        if not isinstance(item, dict) or set(item) != {"claim", "verdict", "refs"}:
            reject("wrong_item_shape")
        key, verdict, refs = item["claim"], item["verdict"], item["refs"]
        if not isinstance(key, str) or key not in KEYS or key in seen:
            reject("unknown_or_duplicate_claim")
        if verdict not in VERDICTS:
            reject("unknown_verdict")
        if (not isinstance(refs, list) or len(refs) > 1
                or any(not isinstance(ref, str) or ref not in cards for ref in refs)):
            reject("invalid_reference")
        seen[key] = dict(item, validation="grounded" if (verdict, refs) == oracle(cards, key) else "unsupported")
    return [seen[key] for key in KEYS]


def review(cards, count, responder, primary=True, primary_responder=None, *, rules=RULES):
    reports = []
    for i in range(count):
        name = f"worker-{i + 1}"
        task = assignment(cards, name, rules=rules)
        try:
            reply, receipt = responder(task, i)
            reports.append({"id": name, "status": "reviewed", "items": checked(cards, task, reply),
                            "receipt": receipt})
        except ProviderError as error:
            row = {"id": name, "status": "failed", "code": str(error)}
            if hasattr(error, "finish_reason"):
                row["finish_reason"] = error.finish_reason
            if hasattr(error, "validation_issue"):
                row["validation_issue"] = error.validation_issue
            if hasattr(error, "usage"):
                row.update(input_tokens=error.usage[0], output_tokens=error.usage[1])
            reports.append(row)
    if primary:
        # Forward peer claims and references only. The local grading remains private.
        peers = [{"worker": row["id"], "items": [{k: item[k] for k in ("claim", "verdict", "refs")}
                                                  for item in row["items"]]}
                 for row in reports if row["status"] == "reviewed"]
        task = assignment(cards, "primary", peers, rules=rules)
        try:
            answer, receipt = primary_responder(task) if primary_responder else (mock(cards, task), {})
            result = checked(cards, task, answer)
            primary_result = {"status": "reviewed" if primary_responder else "mock_reviewed",
                              "items": result, "receipt": receipt}
        except ProviderError as error:
            primary_result = {"status": "failed", "code": str(error)}
    else:
        primary_result = {"status": "unavailable", "code": "primary_completion_quota"}
    return {"workers": reports, "primary": primary_result, "advisory_only": True}


def payload(task):
    schema = {"type": "object", "required": ["id", "items"], "additionalProperties": False,
              "properties": {"id": {"type": "string", "enum": [task["id"]]},
                             "items": {"type": "array", "minItems": len(KEYS), "maxItems": len(KEYS),
                                       "items": {"type": "object", "additionalProperties": False,
                                                 "required": ["claim", "verdict", "refs"],
                                                 "properties": {
                                                     "claim": {"type": "string", "enum": list(KEYS)},
                                                     "verdict": {"type": "string", "enum": list(VERDICTS)},
                                                     "refs": {"type": "array", "minItems": 0, "maxItems": 1,
                                                              "items": {"type": "string", "enum": list(KEYS[:4])}},
                                                 }}}}}
    body = live.canonical({
        "model": WORKER["model"], "reasoning_effort": "none", "max_tokens": WORKER["output_limit"],
        "response_format": {"type": "json_schema", "json_schema": {"name": "vault_review", "schema": schema}},
        "messages": [
            {"role": "system", "content": "Review only the supplied synthetic facts. Return only valid JSON with "
             "id and items using the supplied schema. Give no prose, code, or extra fields. Use the rule named "
             "by each fact and cite the matching fact. GENERAL asks whether the evidence is sufficient."},
            {"role": "user", "content": live.canonical(task).decode("ascii")},
        ],
    })
    if len(body) + 1024 > WORKER["input_limit"]:
        raise ProviderError("blind_input_limit")
    return body


def plan_for(cards, count, evidence_hash):
    if count not in (1, 2):
        raise ProviderError("invalid_worker_count")
    calls = [{"role": "worker", "id": f"worker-{i + 1}",
              "reserved_microusd": live.reservation(WORKER)} for i in range(count)]
    plan = {"endpoint": WORKER["endpoint"], "model": WORKER["model"], "slots": list(SLOTS),
            "calls": calls, "maximum_reserved_microusd": sum(row["reserved_microusd"] for row in calls),
            "input_token_limit": WORKER["input_limit"], "output_token_limit": WORKER["output_limit"],
            "policy_sha256": live.digest(WORKER), "evidence_sha256": evidence_hash,
            "request_sha256": [hashlib.sha256(payload(assignment(cards, row["id"]))).hexdigest()
                               for row in calls]}
    return dict(plan, approval_sha256=live.digest(plan))


def worker_run(root, cards, plan, approval, *, loader=provider_secrets, transport=live.send):
    if not isinstance(approval, str) or not re.fullmatch(r"[a-f0-9]{64}", approval) or not hmac.compare_digest(
        approval, plan["approval_sha256"]
    ):
        raise ProviderError("approval_mismatch")
    found = loader(local_path(root, "api.env"), SLOTS)
    keys = list(dict.fromkeys(found[name] for name in SLOTS if found.get(name)))
    if not keys:
        raise ProviderError("missing_worker_credential")
    local_path(root, "runs/ai-spend.sqlite3-journal")
    ledger = live.SpendLedger(local_path(root, "runs/ai-spend.sqlite3"))
    try:
        tickets = ledger.admit(plan, approval, {"worker": WORKER})

        def responder(task, index):
            body = payload(task)
            if hashlib.sha256(body).hexdigest() != plan["request_sha256"][index]:
                raise ProviderError("approved_request_changed")
            ticket = tickets[task["actor"]]
            ledger.start(ticket, WORKER)
            began = time.monotonic()
            try:
                reply, counts = transport(WORKER, keys[index % len(keys)], body)
                if counts[0] > WORKER["input_limit"] or counts[1] > WORKER["output_limit"]:
                    raise ProviderError("usage_exceeds_reservation")
            except ProviderError as error:
                ledger.finish(ticket, str(error), getattr(error, "usage", None))
                raise
            ledger.finish(ticket, "response_received", counts)
            return reply, {"input_tokens": counts[0], "output_tokens": counts[1],
                           "wall_ms": round((time.monotonic() - began) * 1000),
                           "estimated_microusd": (counts[0] * 120000 + counts[1] * 450000 + 999999) // 1000000}

        try:
            return review(cards, len(plan["calls"]), responder, primary=False)
        finally:
            ledger.discard_unused(tickets)
    finally:
        ledger.db.close()


def main(argv=None):
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("mode", choices=["mock", "plan-worker", "live-worker"])
    parser.add_argument("--run", required=True)
    parser.add_argument("--workers", type=int, choices=[0, 1, 2], default=1)
    parser.add_argument("--approve-plan")
    args = parser.parse_args(argv)
    try:
        if not re.fullmatch(r"[0-9a-f]{32}", args.run):
            raise ProviderError("invalid_benchmark_id")
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            saved = queue.report(args.run)
        cards = observations(saved)
        identity = saved["evidence_hash"]
        if args.mode == "mock":
            result = review(cards, args.workers, lambda item, i: (mock(cards, item, wrong=(i == 0)), {}))
        else:
            plan = plan_for(cards, args.workers, identity)
            if args.mode == "plan-worker":
                print(json.dumps(plan))
                return 0
            result = worker_run(ROOT, cards, plan, args.approve_plan)
        result.update(mode=args.mode, source_run=args.run, evidence_sha256=identity)
        print(json.dumps(save(ROOT, result)))
        return 0 if all(row["status"] == "reviewed" for row in result["workers"]) else 3
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
        return 2
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        print('{"status":"blocked","code":"blind_review_unavailable"}')
        return 2


if __name__ == "__main__":
    sys.exit(main())
