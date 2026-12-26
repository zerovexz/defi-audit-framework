"""One-call synthetic connectivity, with an explicit approval mode for each path."""
from contextlib import closing
import hashlib
import hmac
import json
from pathlib import Path
import re
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import DiagnosticParser, ROOT, local_path
import live_review as live
from provider_credentials import BOONGLE_SLOT, provider_secrets
from providers import ProviderError

ENDPOINT = "https://boongle-ai.bond/v1/chat/completions"
HOST = "https://boongle-ai.bond"
MODEL = "gpt-6.1-sol"
ABL_ENDPOINT = "https://abliterator.ai/v1/chat/completions"
ABL_MODEL = "deepseek-v4.1-flash-abliterated"


def plan_for(rate_input, rate_output, cap):
    if any(type(n) is not int or not 1 <= n <= 10**9 for n in (rate_input, rate_output, cap)):
        raise ProviderError("confirmed_rates_and_cap_required")
    profile = {"id": "boongle-primary", "role": "primary", "enabled": True, "api": "chat",
               "endpoint": ENDPOINT, "model": MODEL, "credential_origin": HOST,
               "credential_names": [BOONGLE_SLOT], "account": "boongle-local",
               "budget_micros": cap, "max_requests": 1, "concurrency": 1, "requests_per_minute": 1,
               "input_micros_per_million": rate_input, "output_micros_per_million": rate_output,
               "input_limit": 1024, "output_limit": 256}
    config = {"schema": 1, "providers": [profile]}
    payload = {"model": MODEL, "reasoning_effort": "high", "max_tokens": profile["output_limit"], "stream": True,
               "messages": [{"role": "user", "content": 'Return only this JSON object: {"ready":true}'}]}
    body = live.canonical(payload)
    implementation = [hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (__file__, live.__file__)]
    plan = live.approval_plan(config, live.digest("public_synthetic_connectivity_probe"),
                              live.digest({"packet": payload, "implementation": implementation}), False)
    if plan["maximum_reserved_microusd"] > cap:
        raise ProviderError("quote_exceeds_cap")
    plan.pop("approval_sha256")
    plan.update(purpose="single_synthetic_connectivity_request", requested_max_microusd=cap,
                reasoning_effort="high", timeout_seconds=60)
    return config, dict(plan, approval_sha256=live.digest(plan)), body


def execute_probe(root, config, plan, body, approval, *, loader=provider_secrets, transport=live.send):
    if not isinstance(approval, str) or not re.fullmatch(r"[a-f0-9]{64}", approval):
        raise ProviderError("approval_mismatch")
    if not hmac.compare_digest(approval, plan["approval_sha256"]):
        raise ProviderError("approval_mismatch")
    profile = live.profiles(config)["primary"]
    key = loader(local_path(root, "api.env"), [BOONGLE_SLOT]).get(BOONGLE_SLOT)
    if not key:
        raise ProviderError("missing_boongle_credential")
    local_path(root, "runs/ai-spend.sqlite3-journal")
    ledger = live.SpendLedger(local_path(root, "runs/ai-spend.sqlite3"))
    try:
        tickets = ledger.admit(plan, approval, {"primary": profile})
        ticket = tickets["primary"]
        try:
            ledger.start(ticket, profile)
            reply, usage = transport(profile, key, body)
            if usage[0] > profile["input_limit"] or usage[1] > profile["output_limit"]:
                raise ProviderError("usage_exceeds_reservation")
            if not isinstance(reply, dict) or set(reply) != {"ready"} or reply["ready"] is not True:
                ledger.finish(ticket, "invalid_probe_response", usage)
                raise ProviderError("invalid_probe_response")
            ledger.finish(ticket, "response_received", usage)
            return {"status": "connected", "endpoint": ENDPOINT, "model": MODEL,
                    "input_tokens": usage[0], "output_tokens": usage[1],
                    "maximum_reserved_microusd": plan["maximum_reserved_microusd"]}
        except ProviderError as error:
            ledger.finish(ticket, str(error))
            raise
        finally:
            ledger.discard_unused(tickets)
    finally:
        ledger.db.close()


def one_request(root, provider, *, loader=provider_secrets, transport=live.send):
    """Explicit user authorization for one diagnostic without a caller token cap."""
    if provider == "boongle":
        endpoint, model, slot, effort = ENDPOINT, MODEL, BOONGLE_SLOT, "high"
    elif provider == "abliterator":
        endpoint, model, slot, effort = ABL_ENDPOINT, ABL_MODEL, "ABL_WORKER1_KEY", "low"
    else:
        raise ProviderError("unknown_probe_provider")
    key = loader(local_path(root, "api.env"), [slot]).get(slot)
    if not key:
        raise ProviderError("missing_probe_credential")
    path = local_path(root, "runs/provider-checks.sqlite3")
    local_path(root, "runs/provider-checks.sqlite3-journal")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS one_request(
                   provider TEXT PRIMARY KEY, endpoint TEXT NOT NULL, model TEXT NOT NULL,
                   state TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER)""")
        row = db.execute("INSERT OR IGNORE INTO one_request VALUES (?, ?, ?, 'attempt_started', NULL, NULL)",
                         (provider, endpoint, model))
        if row.rowcount != 1:
            raise ProviderError("probe_already_attempted")
        db.commit()
        profile = {"endpoint": endpoint, "credential_origin": live.origin(endpoint), "api": "chat"}
        payload = {"model": model, "reasoning_effort": effort,
                   "messages": [{"role": "user", "content": 'Reply only: {"ready":true}'}]}
        payload.update({"stream": True} if provider == "boongle" else {"response_format": {"type": "json_object"}})
        body = live.canonical(payload)
        try:
            reply, usage = transport(profile, key, body)
            if not isinstance(reply, dict) or set(reply) != {"ready"} or reply["ready"] is not True:
                raise ProviderError("invalid_probe_response")
        except ProviderError as error:
            db.execute("UPDATE one_request SET state=? WHERE provider=?", (str(error), provider))
            db.commit()
            raise
        db.execute("UPDATE one_request SET state='connected',input_tokens=?,output_tokens=? WHERE provider=?",
                   (*usage, provider))
        db.commit()
        return {"status": "connected", "provider": provider, "endpoint": endpoint, "model": model,
                "input_tokens": usage[0], "output_tokens": usage[1]}


def main(argv=None):
    parser = DiagnosticParser(description=__doc__)
    options = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "live"):
        command = options.add_parser(action)
        command.add_argument("--input-micros-per-million", type=int, required=True)
        command.add_argument("--output-micros-per-million", type=int, required=True)
        command.add_argument("--cap-microusd", type=int, required=True)
        if action == "live":
            command.add_argument("--approve-plan", required=True)
    single = options.add_parser("one-request")
    single.add_argument("--provider", required=True, choices=["boongle", "abliterator"])
    single.add_argument("--accept-unknown-charge", required=True, action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "one-request":
            print(json.dumps(one_request(ROOT, args.provider)))
            return 0
        config, plan, body = plan_for(args.input_micros_per_million, args.output_micros_per_million, args.cap_microusd)
        report = (plan if args.action == "plan" else
                  execute_probe(ROOT, config, plan, body, args.approve_plan))
        print(json.dumps(report))
        return 0
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
        return 2
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
        print('{"status":"blocked","code":"local_probe_unavailable"}')
        return 2


if __name__ == "__main__":
    sys.exit(main())
