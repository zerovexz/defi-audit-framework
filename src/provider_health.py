import argparse
import http.client
import json
from pathlib import Path
import ssl
import sys
import time
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import ROOT, local_path

import live_review
from provider_credentials import BOONGLE_SLOT, provider_secrets
from provider_probe import ABL_ENDPOINT, ABL_MODEL, ENDPOINT, MODEL
from providers import ProviderError

ROUTES = {"boongle": (ENDPOINT, MODEL, BOONGLE_SLOT, "high"),
          "abliterator": (ABL_ENDPOINT, ABL_MODEL, "ABL_WORKER1_KEY", "low")}

def main(name, *, plain=False):
    endpoint, model, slot, effort = ROUTES[name]
    parts = urlsplit(endpoint)
    secret = provider_secrets(local_path(ROOT, "api.env"), [slot]).get(slot)
    if not secret:
        return {"provider": name, "state": "credential_missing"}
    report = {"provider": name, "endpoint": endpoint, "model": model, "reasoning_effort": effort,
              "credential_present": True, "route": "plain_chat" if plain else "configured_chat"}
    connection = http.client.HTTPSConnection(parts.hostname, timeout=12, context=ssl.create_default_context())
    try:
        connection.request("GET", "/v1/models", headers={"Authorization": "Bearer " + secret,
                                                        "Accept": "application/json"})
        response = connection.getresponse()
        report["catalog_http"] = response.status
        raw = response.read(256 * 1024 + 1)
        if response.status == 200 and len(raw) <= 256 * 1024:
            catalog = json.loads(raw)
            report["catalog_model_listed"] = any(row.get("id") == model for row in catalog["data"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):
        report["catalog_note"] = "catalog_unavailable_or_invalid"
    finally:
        connection.close()
    profile = {"endpoint": endpoint, "credential_origin": live_review.origin(endpoint), "api": "chat"}
    payload = {"model": model, "messages": [{"role": "user", "content": 'Reply with this JSON object only: {"ready":true}'}],
               "reasoning_effort": effort}
    if plain:
        payload.pop("reasoning_effort")
        report["reasoning_effort"] = None
    if name == "abliterator":
        payload["response_format"] = {"type": "json_object"}
    else:
        payload["stream"] = True
        report["stream"] = True
    began = time.monotonic()
    try:
        billing = {}
        reply, tokens = live_review.send(profile, secret, live_review.canonical(payload), billing=billing)
        report.update(billing)
        report.update(completion_http=200, state="validated" if type(reply) is dict and reply == {"ready": True}
                      and type(reply["ready"]) is bool else "invalid_probe_response",
                      input_tokens=tokens[0], output_tokens=tokens[1])
    except ProviderError as error:
        report.update(state=str(error), completion_http=getattr(error, "http_status", None))
        if getattr(error, "usage", None) is not None:
            report.update(input_tokens=error.usage[0], output_tokens=error.usage[1])
    report["completion_wall_ms"] = round(1000 * (time.monotonic() - began))
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Authorized one-completion diagnostic with redacted output.")
    parser.add_argument("provider", choices=ROUTES)
    parser.add_argument("--plain-boongle", action="store_true")
    parser.add_argument("--authorize-live-diagnostic", action="store_true", required=True)
    args = parser.parse_args()
    if args.plain_boongle and args.provider != "boongle":
        parser.error("The plain diagnostic applies only to Boongle.")
    try:
        diagnostic = main(args.provider, plain=args.plain_boongle)
    except ProviderError as error:
        diagnostic = {"provider": args.provider, "state": str(error)}
    print(json.dumps(diagnostic, sort_keys=True))
    sys.exit(0 if diagnostic["state"] == "validated" else 2)
