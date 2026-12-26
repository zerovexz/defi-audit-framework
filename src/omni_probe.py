"""Plan and run one redacted, unpriced Omni Responses compatibility probe."""
from contextlib import closing
import hmac
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import Blocked, DiagnosticParser, ROOT, local_path
import live_review as live
import omni_settings as omni
from provider_credentials import OMNI_SLOT, provider_secrets
from providers import ProviderError


PROMPT = "Reply with exactly: BENCH OK"
OUTPUT_LIMIT = 16


def plan_and_request():
    profile = omni.configuration(unpriced_probe=True)["providers"][0]
    profile.update(input_limit=8192, output_limit=OUTPUT_LIMIT)
    omni.check(profile)
    request = live.canonical({"model": omni.MODEL, "input": PROMPT, "max_output_tokens": OUTPUT_LIMIT,
                              "store": False, "stream": True})
    plan = {"scope": "one fixed synthetic Omni compatibility request", "endpoint": omni.ENDPOINT,
            "model": omni.MODEL, "stream": True, "max_output_tokens": OUTPUT_LIMIT,
            "request_sha256": live.digest(json.loads(request)), "policy_sha256": live.digest(profile),
            "charge_policy": "explicit_one_request_unverified_charge",
            "calls": [{"role": "primary", "reserved_microusd": 0}]}
    return dict(plan, approval_sha256=live.digest(plan)), profile, request


def probe(root, approval, *, transport=live.send, load=provider_secrets):
    plan, profile, body = plan_and_request()
    if not isinstance(approval, str) or not hmac.compare_digest(approval, plan["approval_sha256"]):
        raise ProviderError("approval_mismatch")
    key = load(local_path(root, "api.env"), [OMNI_SLOT]).get(OMNI_SLOT)
    if not key:
        raise ProviderError("missing_omni_credential")
    local_path(root, "runs/ai-spend.sqlite3-journal")
    ledger = live.SpendLedger(local_path(root, "runs/ai-spend.sqlite3"))
    with closing(ledger.db):
        tickets = ledger.admit(plan, approval, {"primary": profile})
        ticket = tickets["primary"]
        billing = {}
        usage = None
        try:
            ledger.start(ticket, profile)
            message, usage = transport(profile, key, body, billing=billing, text_reply=True)
            if usage[0] > profile["input_limit"] or usage[1] > OUTPUT_LIMIT:
                raise ProviderError("usage_exceeds_reservation")
            matched = message.strip() == "BENCH OK"
            ledger.finish(ticket, "response_received", usage)
            result = {"status": "verified" if matched else "incomplete", "expected_text_matched": matched,
                      "model_reported_as_configured": True, "responses_sse_completed": True}
        except ProviderError as error:
            usage = usage or getattr(error, "usage", None)
            ledger.finish(ticket, str(error), usage)
            result = {"status": "incomplete", "code": str(error), "http_status": getattr(error, "http_status", None)}
        except KeyboardInterrupt:
            ledger.finish(ticket, "cancelled_after_start", usage)
            raise
        finally:
            ledger.discard_unused(tickets)
    result.update(endpoint=omni.ENDPOINT, requested_model=omni.MODEL, maximum_output_tokens=OUTPUT_LIMIT,
                  provider_reported_cost_usd=billing.get("provider_reported_cost_usd"),
                  account_context_and_limits_verified=False)
    if usage is not None:
        result.update(input_tokens=usage[0], output_tokens=usage[1])
    return result


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "live"))
    parser.add_argument("--approve-plan")
    parser.add_argument("--accept-unpriced-once", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "plan":
            result = plan_and_request()[0]
        elif not args.accept_unpriced_once:
            raise ProviderError("unknown_charge_not_authorized")
        else:
            result = probe(ROOT, args.approve_plan)
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get("status") == "incomplete" else 0
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
    except (Blocked, OSError, sqlite3.Error):
        print('{"status":"blocked","code":"omni_probe_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
