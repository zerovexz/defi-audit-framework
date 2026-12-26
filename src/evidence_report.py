"""Consolidated local evidence report for the pinned ERC-4626 benchmark."""
from contextlib import closing
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import DiagnosticParser, ROOT, bounded_read, local_path
import live_review as live
from phase2 import Queue
from providers import ProviderError
from review_board import observations, oracle


def combine(saved, envelopes):
    cards = observations(saved)
    evidence = saved["artifact"]["observation"]
    checks = [
        {"id": card, "observed": value, "verdict": oracle(cards, card)[0],
         "evidence_kind": "reproduced_benchmark_failure" if oracle(cards, card)[0] == "contradicted"
         else "deterministic_fixture_result",
         "support": [{"engine": "forge-erc4626", "validated": True}]}
        for card, value in cards.items()
    ]
    checks.append({"id": "GENERAL", "verdict": "insufficient", "evidence_kind": "untested_area", "support": []})
    by_id = {row["id"]: row for row in checks}
    review_status = []
    for envelope in envelopes:
        report = envelope["report"]
        if (envelope["sha256"] != live.digest(report) or report["evidence_sha256"] != saved["evidence_hash"]
                or report["source_run"] != saved["id"]):
            raise ProviderError("review_provenance_mismatch")
        if report["mode"] == "mock":
            continue
        review_status.append({"review_id": report["review_id"],
                              "primary_status": report["primary"]["status"],
                              "workers": [{k: row[k] for k in ("id", "status", "code", "receipt") if k in row}
                                          for row in report["workers"]]})
        for worker in report["workers"]:
            for item in worker.get("items", []):
                by_id[item["claim"]]["support"].append({
                    "engine": "abliterator-worker", "review": report["review_id"],
                    "kind": "ai_observation" if item["validation"] == "grounded" else "unsupported_ai_conclusion",
                    "verdict": item["verdict"], "citations": item["refs"], "validated": False,
                })
    model, = (row["model"] for row in evidence["tools"] if row["tool"] == "hypothesis")
    checks.append({"id": "MODEL", "evidence_kind": "sampled_abstract_model", "observed": model,
                   "verdict": "bounded_sample_matched", "support": [{"engine": "hypothesis", "validated": True}]})
    return {"schema": 1, "source_run": saved["id"], "evidence_sha256": saved["evidence_hash"],
            "claims": checks, "review_status": review_status,
            "coverage_limits": ["no ERC-4626 certification", "no overall DeFi coverage claim",
                                                "abstract arithmetic samples do not verify deployed bytecode"]}


def diagnostics(root):
    path = local_path(root, "runs/relay-diagnostics.sqlite3")
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(
            "SELECT id,result,http_status,input_tokens,output_tokens,wall_ms FROM diagnostic ORDER BY id")]


def main(argv=None):
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--run")
    parser.add_argument("--review", action="append", default=[])
    parser.add_argument("--provider-status", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.provider_status:
            print(json.dumps({"relay_diagnostics": diagnostics(ROOT)}))
            return 0
        if not args.run or not all(re.fullmatch(r"[a-f0-9]{32}", s) for s in [args.run, *args.review]):
            raise ProviderError("invalid_artifact_id")
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            saved = queue.report(args.run)
        envelopes = [json.loads(bounded_read(local_path(ROOT, f"runs/review-{s}.json"), 131072))
                     for s in dict.fromkeys(args.review)]
        print(json.dumps(combine(saved, envelopes)))
        return 0
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
        return 2
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        print('{"status":"blocked","code":"evidence_report_unavailable"}')
        return 2


if __name__ == "__main__":
    sys.exit(main())
