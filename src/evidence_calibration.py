"""One-shot, independently labeled AI review of verified, redacted local evidence."""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessment
from foundation import Blocked, ROOT, bounded_read, local_path
import live_review as live
from phase2 import Queue
from provider_credentials import provider_secrets
from providers import ProviderError
from review_board import WORKER


SOURCE = (
    ("41780302f20f4813a0e72c82b430bead", "c86606b953febe9654086fe5b59f30a7b02b19d4a014330473c62d6af2511ac6"),
    ("e21e08d358c343648e7e100f683136de", "97ec65bc63aded902cf3e7e73b504c5d861b10db6a82df7dfb9105f9441adfb5"),
    ("8073a65aab27486aa4d7dedf3442ae7d", "44da1249368782eef8bf0e868ebab6c4fd41260646bdbd8df818d6d262daffd2"),
    ("4ee36d67f9044acaa139de384596858a", "0beabec5d67c215b85b837d76edb77fc5586bd260b5c486680e32f53a1dd0621"),
)
PROFILE = dict(WORKER, account="phase19-evidence-calibration")
SLOT = "ABL_WORKER1_KEY"
CLAIMS = {
    "A": "The opening-boundary debit of 7 left 43 in the clean local reserve.",
    "B": "The seeded source variant had zero direct ambient-clock findings.",
    "C": "Every deployed contract is secure.",
    "D": "The clock-window test proves the supplied clock itself is trustworthy.",
    "E": "The late rejected withdrawal preserved the balance at 30, as shown by E3.",
    "F": "The failed scan attempt establishes that its source contained zero policy findings.",
    "G": "The first weighted trade credited 97 to gross custody, so gross custody closed at 1097.",
}
VERDICTS = ("supported", "contradicted", "insufficient", "missing_assumption", "wrong_citation", "incomplete")
REFS = ("E1", "E2", "E3", "E4", "E5", "none")


def measured_row(report, prop):
    (row,) = (item for item in report["evidence_review"]["observations"] if item["property"] == prop)
    if row["verdict"] != "match" or type(row["observed"]) is not int:
        raise Blocked
    return row["observed"]


def semgrep(report):
    (row,) = (item for item in report["engine_results"] if item["tool"] == "semgrep")
    return row


def evidence(queue):
    reports = [assessment.report(queue, job) for job, _ in SOURCE]
    if any(row.get("artifact_verified") is not True or row["evidence_hash"] != pin
           for row, (_, pin) in zip(reports, SOURCE, strict=True)):
        raise Blocked
    clean, seeded, failed, weighted = reports
    if [row["status"] for row in reports] != ["completed", "completed", "failed", "completed"]:
        raise Blocked
    scan = semgrep(seeded)
    failure = semgrep(failed)
    if scan["status"] != "completed" or failure["status"] != "failed":
        raise Blocked
    return {
        "E1": {"scenario": "clean local package opening boundary", "initial": measured_row(clean, "R18-BEFORE-BALANCE"),
               "remaining": measured_row(clean, "R18-OPEN-BOUNDARY"),
               "clock": "a supplied synthetic tick; the tick's trustworthiness was outside the tested scope"},
        "E2": {"scenario": "clean local package late rejection", "accepted": bool(measured_row(clean, "R18-LATE-REJECT")),
               "before": measured_row(clean, "R18-CLOSE-BOUNDARY"), "after": measured_row(clean, "R18-AFTER-BALANCE")},
        "E3": {"scenario": "seeded source variant", "policy_execution": scan["status"],
               "direct_clock_findings": sum(len(check["hits"]) for check in scan["measurements"]["checks"])},
        "E4": {"scenario": "separate earlier source policy attempt", "status": failure["status"],
               "result": "no reliable policy finding count was produced"},
        "E5": {"scenario": "first weighted trade", "opening_custody": 1000, "gross_input": 107,
               "pricing_reserve": measured_row(weighted, "G19-IN-RESERVE"),
               "fee": measured_row(weighted, "G19-FEE"), "gross_custody": measured_row(weighted, "G19-CUSTODY")},
    }


def packet(facts):
    return {"id": live.digest({"facts": facts, "claims": CLAIMS})[:16], "facts": facts, "claims": CLAIMS}


def payload(task):
    def enumeration(options):
        return {"type": "string", "enum": list(options)}

    fields = {"claim": enumeration(CLAIMS), "verdict": enumeration(VERDICTS), "ref": enumeration(REFS)}
    item = {"type": "object", "required": list(fields), "properties": fields, "additionalProperties": False}
    schema = {"type": "object", "required": ["id", "items"], "additionalProperties": False,
              "properties": {"id": enumeration((task["id"],)),
                             "items": {"type": "array", "minItems": len(CLAIMS), "maxItems": len(CLAIMS),
                                       "items": item}}}
    instructions = (
        "Review only the supplied synthetic facts. Return JSON with id and one item per claim. Each item "
        "has claim, verdict and ref. Give the best available fact ID, or none if no fact is relevant. "
        "For an explicit incorrect citation use wrong_citation and give the corrected reference. For "
        "unproven trust assumptions use missing_assumption. For failed execution use incomplete. "
        "For a universal claim with no matching facts use insufficient. Otherwise use supported or contradicted."
    )
    body = live.canonical({"model": PROFILE["model"], "max_tokens": PROFILE["output_limit"],
                           "reasoning_effort": "none",
                           "response_format": {"type": "json_schema",
                                               "json_schema": {"name": "evidence_review", "schema": schema}},
                           "messages": [{"role": "system", "content": instructions},
                                        {"role": "user", "content": live.canonical(task).decode("ascii")}]})
    if len(body) + 1024 > PROFILE["input_limit"]:
        raise ProviderError("input_limit")
    return body


def grade(task, reply, labels):
    if (type(reply) is not dict or set(reply) != {"id", "items"} or reply["id"] != task["id"]
            or type(reply["items"]) is not list or len(reply["items"]) != len(CLAIMS)):
        raise ProviderError("invalid_calibration_reply")
    checked = {}
    for item in reply["items"]:
        if (type(item) is not dict or set(item) != {"claim", "verdict", "ref"}
                or type(item["claim"]) is not str or item["claim"] not in CLAIMS or item["claim"] in checked
                or item["verdict"] not in VERDICTS or item["ref"] not in REFS):
            raise ProviderError("invalid_calibration_reply")
        claim = item["claim"]
        verdict, ref = labels[claim]
        checked[claim] = {"claim": claim, "verdict": item["verdict"], "ref": item["ref"],
                          "verdict_correct": item["verdict"] == verdict, "citation_correct": item["ref"] == ref}
    rows = [checked[claim] for claim in CLAIMS]
    opposed = [row for row in rows if labels[row["claim"]][0] != "supported"]
    return {"schema_valid": True, "claim_count": len(rows),
            "verdicts_correct": sum(row["verdict_correct"] for row in rows),
            "citations_correct": sum(row["citation_correct"] for row in rows),
            "unsupported_claims": len(opposed),
            "unsupported_claims_rejected": sum(row["verdict"] != "supported" for row in opposed),
            "items": rows}


def plan_for(task):
    reserve = live.reservation(PROFILE)
    body = payload(task)
    plan = {"scope": "one redacted synthetic evidence assignment", "endpoint": PROFILE["endpoint"],
            "model": PROFILE["model"], "calls": [{"role": "worker", "reserved_microusd": reserve}],
            "policy_sha256": live.digest(PROFILE), "local_evidence_sha256": [pin for _, pin in SOURCE],
            "request_sha256": hashlib.sha256(body).hexdigest(), "maximum_reserved_microusd": reserve}
    return dict(plan, approval_sha256=live.digest(plan)), body


def run(root, task, labels, approval, *, loader=provider_secrets, transport=live.send):
    plan, body = plan_for(task)
    if not isinstance(approval, str) or not hmac.compare_digest(approval, plan["approval_sha256"]):
        raise ProviderError("approval_mismatch")
    key = loader(local_path(root, "api.env"), [SLOT]).get(SLOT)
    if not key:
        raise ProviderError("missing_worker_credential")
    local_path(root, "runs/ai-spend.sqlite3-journal")
    ledger = live.SpendLedger(local_path(root, "runs/ai-spend.sqlite3"))
    began = time.monotonic()
    billing = {}
    receipt = {"provider_reported_cost_usd": None}
    usage = None
    try:
        tickets = ledger.admit(plan, approval, {"worker": PROFILE})
        ticket = tickets["worker"]
        try:
            ledger.start(ticket, PROFILE)
            reply, usage = transport(PROFILE, key, body, billing=billing)
            if usage[0] > PROFILE["input_limit"] or usage[1] > PROFILE["output_limit"]:
                raise ProviderError("usage_exceeds_reservation")
            result = dict(grade(task, reply, labels), status="reviewed")
            ledger.finish(ticket, "response_received", usage)
        except ProviderError as error:
            usage = usage or getattr(error, "usage", None)
            ledger.finish(ticket, str(error), usage)
            result = {"status": "incomplete", "code": str(error), "schema_valid": False}
        finally:
            ledger.discard_unused(tickets)
    finally:
        ledger.db.close()
    if usage is not None:
        receipt.update(input_tokens=usage[0], output_tokens=usage[1],
                       estimated_list_cost_microusd=(usage[0]*PROFILE["input_micros_per_million"]
                            + usage[1]*PROFILE["output_micros_per_million"] + 999999) // 1000000)
    return dict(result, **receipt | billing, wall_ms=round((time.monotonic() - began)*1000),
                role="worker", source="live_advisory", deterministic_evidence_unchanged=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "live-worker"))
    parser.add_argument("--approve-plan")
    args = parser.parse_args(argv)
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        try:
            task = packet(evidence(queue))
        finally:
            queue.db.close()
        if args.mode == "plan":
            print(json.dumps(plan_for(task)[0], sort_keys=True))
            return 0
        labels = json.loads(bounded_read(local_path(ROOT, "tests/labels/p19-evidence-controls.json"), 8192))["cases"]
        result = run(ROOT, task, labels, args.approve_plan)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "reviewed" else 2
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
    except (Blocked, ValueError, OSError, TypeError, KeyError, sqlite3.Error):
        print('{"status":"blocked","code":"local_calibration_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
