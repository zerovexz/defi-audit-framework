"""Replay the guide's minimal Boongle Chat Completions request, with no tool access."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import DiagnosticParser, ROOT, local_path
import live_review as live
from provider_credentials import BOONGLE_SLOT, provider_secrets
from providers import ProviderError

ENDPOINT = "https://boongle-ai.bond/v1/chat/completions"
ORIGIN = "https://boongle-ai.bond"
MODEL = "gpt-6.1-sol"


def diagnose(root, *, loader=provider_secrets, transport=live.send):
    credential = loader(local_path(root, "api.env"), [BOONGLE_SLOT]).get(BOONGLE_SLOT)
    if not credential:
        raise ProviderError("missing_boongle_credential")
    path = local_path(root, "runs/relay-diagnostics.sqlite3")
    local_path(root, "runs/relay-diagnostics.sqlite3-journal")
    profile = {"endpoint": ENDPOINT, "credential_origin": ORIGIN, "api": "chat_text"}
    # Match the documented working request shape. No response_format, reasoning knob, or token limit.
    payload = {"model": MODEL, "messages": [{"role": "user", "content": "Reply only with OK."}]}
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS diagnostic(
                   id TEXT PRIMARY KEY, result TEXT NOT NULL, http_status INTEGER,
                   input_tokens INTEGER, output_tokens INTEGER, wall_ms INTEGER)""")
        inserted = db.execute("INSERT OR IGNORE INTO diagnostic VALUES ('guide-v1','started',NULL,NULL,NULL,NULL)")
        if inserted.rowcount != 1:
            raise ProviderError("guide_probe_already_attempted")
        db.commit()
        start = time.monotonic()
        usage = (None, None)
        http_status = None
        try:
            text, usage = transport(profile, credential, live.canonical(payload))
            http_status = 200
            result = "connected" if text.strip().rstrip(".").upper() == "OK" else "unexpected_probe_content"
        except ProviderError as error:
            result = str(error)
            http_status = getattr(error, "http_status", None)
        wall = round((time.monotonic() - start) * 1000)
        db.execute("UPDATE diagnostic SET result=?,http_status=?,input_tokens=?,output_tokens=?,wall_ms=?",
                   (result, http_status, *usage, wall))
        return {"result": result, "http_status": http_status, "input_tokens": usage[0],
                "output_tokens": usage[1], "wall_ms": wall, "endpoint": ENDPOINT, "model": MODEL}


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--approved-one-shot", action="store_true", required=True)
    parser.parse_args()
    try:
        result = diagnose(ROOT)
        print(json.dumps(result))
        return 0 if result["result"] == "connected" else 3
    except ProviderError as error:
        print(json.dumps({"result": str(error)}))
        return 2
    except (OSError, sqlite3.Error, ValueError):
        print('{"result":"relay_diagnostic_unavailable"}')
        return 2


if __name__ == "__main__":
    sys.exit(main())
