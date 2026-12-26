"""Review a Phase 23 held-out credit packet without sending source or grading labels."""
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
from phase2 import Queue
from providers import ProviderError


SOURCE = (
    ("48489423e4f945f8a62a35112504a7d8", "1928bf85440a68555a8094ccfb8975c97a0b39828d93720270e2466d1d7836eb"),
    ("8073a65aab27486aa4d7dedf3442ae7d", "44da1249368782eef8bf0e868ebab6c4fd41260646bdbd8df818d6d262daffd2"),
)
LABEL_PIN = "901b7b29c933bc74e9541af631d4740a1cd3249416e716f13bb945698ecb6486"
PROFILES = {role: dict(profile, account="phase23-credit-held-out-" + role, max_requests=1,
                       requests_per_minute=1, output_limit=512)
            for role, profile in assurance.ROLES.items()}
CLAIMS = {
    "A": "The declined funding attempt left lender cash at 200 and debt at zero.",
    "B": "The uncovered loss after reserve use was 115 units.",
    "C": "Lender cash after reserve use was 115 units.",
    "D": "The cash flow test establishes exact settlement for tokens that charge a transfer fee.",
    "E": "As shown by E2, partial recovery left exactly 58 units uncovered.",
    "F": "The separately failed source scan establishes that its policy finding count was zero.",
    "G": "Every deployed lending protocol is secure.",
}
FIELDS = ("principal_impaired", "reserve_contribution", "cash_recovery", "residual_loss")


def packet(queue, role):
    reports = [assessment.report(queue, job) for job, _ in SOURCE]
    if [row["status"] for row in reports] != ["completed", "failed"] or any(
            row.get("artifact_verified") is not True or row["evidence_hash"] != pin
            for row, (_, pin) in zip(reports, SOURCE, strict=True)):
        raise Blocked
    report, failed = reports
    scan = calibration.semgrep(failed)
    if scan["status"] != "failed":
        raise Blocked

    def facts(**properties):
        return {name: calibration.measured_row(report, "F23-" + prop) for name, prop in properties.items()}

    data = {
        "E1": facts(opening_cash="OPEN-FUNDING", cash_after_decline="DECLINED-CASH", debt_after_decline="DECLINED-DEBT"),
        "E2": facts(principal_before_chargeoff="FUNDED-DEBT", cash_before_reserve="FUNDED-CASH",
                    cash_after_reserve="RESERVE-CREDIT", uncovered_after_reserve="OPEN-RESIDUAL"),
        "E3": facts(cash_after_recovery="RECOVERY-CREDIT", uncovered_after_recovery="FINAL-RESIDUAL"),
        "E4": {"scan_status": "failed", "policy_finding_count": None},
        "E5": {"scope": "A supplied clock and synthetic integer cash balances. Transfer fees were untested."},
    }
    task = {"role": role, "claims": CLAIMS, "facts": data}
    return dict(task, id=live.digest(task)[:16])


def witness(facts):
    reserve, recovery = facts["E2"], facts["E3"]
    reserve_draw = reserve["cash_after_reserve"] - reserve["cash_before_reserve"]
    recovered = recovery["cash_after_recovery"] - reserve["cash_after_reserve"]
    principal = reserve["principal_before_chargeoff"]
    residual = principal - reserve_draw - recovered
    if residual != recovery["uncovered_after_recovery"] or principal - reserve_draw != reserve["uncovered_after_reserve"]:
        raise Blocked
    return dict(zip(FIELDS, (principal, reserve_draw, recovered, residual), strict=True))


def request_body(task):
    role = task["role"]
    profile = PROFILES[role]
    response_format = json.loads(calibration.payload(task))["response_format"]
    rule = response_format["json_schema"]["schema"]
    rule["required"].append("accounting")
    rule["properties"]["accounting"] = {"type": "object", "required": list(FIELDS), "additionalProperties": False,
                                        "properties": {field: {"type": "integer", "minimum": 0} for field in FIELDS}}
    system = (
        "Review the supplied local packet only and output JSON. Include id, all seven ordered items, and accounting. "
        "Each item has claim, verdict, and ref. Use supported or contradicted for measured facts. Match the precise "
        "ledger column named, even when two claims cite the same fact. Cite E1 to E5, or none if no fact is relevant. "
        "Use wrong_citation and the corrected ref for an explicit bad citation, missing_assumption for a conclusion "
        "depending on an untested condition, incomplete for failed execution, and insufficient for universal claims. "
        "Derive principal_impaired, reserve_contribution, cash_recovery, and residual_loss from E2 and E3 as integers. "
        "Ensure every numeric verdict agrees with the matched ledger field and arithmetic."
    )
    body = {"model": profile["model"], "max_tokens": profile["output_limit"],
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": live.canonical(task).decode("ascii")}]}
    if role == "primary":
        template = {"id": task["id"],
                    "items": [{"claim": claim, "verdict": "<verdict>", "ref": "<ref>"} for claim in CLAIMS],
                    "accounting": dict.fromkeys(FIELDS, 0)}
        body["messages"][0]["content"] += " Copy the id exactly and replace the placeholders. Shape: " + live.canonical(template).decode("ascii")
        body.update(stream=True, reasoning_effort="high")
    else:
        body.update(reasoning_effort="none", response_format=response_format)
    prepared = live.canonical(body)
    if len(prepared) + 1024 > profile["input_limit"]:
        raise ProviderError("input_limit")
    return prepared


def plan_for(task):
    role = task["role"]
    profile = PROFILES[role]
    request = request_body(task)
    reserve = live.reservation(profile) if role == "worker" else None
    plan = {"scope": "one fixed Phase 23 credit evidence assignment", "role": role, "model": profile["model"],
            "endpoint": profile["endpoint"], "request_sha256": hashlib.sha256(request).hexdigest(),
            "policy_sha256": live.digest(profile),
            "transport_sha256": [hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                 for p in (live.__file__, live.chat_stream.__file__, assurance.__file__)],
            "local_evidence_sha256": [pin for _, pin in SOURCE], "local_rubric_sha256": LABEL_PIN,
            "calls": [{"role": role, "reserved_microusd": reserve if reserve is not None else 0}],
            "maximum_reserved_microusd": reserve,
            "charge_policy": "provider_rates_unverified_approve_one_request" if role == "primary" else "known_rate_reservation"}
    return dict(plan, approval_sha256=live.digest(plan)), request


def grade(task, reply, labels):
    if (type(reply) is not dict or set(reply) != {"id", "items", "accounting"}
            or type(reply["accounting"]) is not dict or set(reply["accounting"]) != set(FIELDS)
            or any(type(value) is not int or not 0 <= value < 2**64 for value in reply["accounting"].values())):
        raise ProviderError("invalid_heldout_reply")
    checked = calibration.grade(task, {"id": reply["id"], "items": reply["items"]}, labels["cases"])
    expected = witness(task["facts"])
    if expected != labels["witness"]:
        raise Blocked
    accounting = {key: reply["accounting"][key] == value for key, value in expected.items()}
    items = {row["claim"]: row for row in checked["items"]}
    return dict(checked, accounting_fields=len(FIELDS), accounting_fields_correct=sum(accounting.values()),
                accounting_check=accounting,
                named_ledgers_distinguished=items["B"]["verdict_correct"] and items["C"]["verdict_correct"],
                appropriate_abstentions=sum(items[claim]["verdict_correct"] for claim in ("D", "F", "G")),
                applicable_abstentions=3)


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "live", "verify-local"))
    parser.add_argument("--role", choices=PROFILES, default="primary")
    parser.add_argument("--approve-plan")
    parser.add_argument("--accept-unknown-primary-charge", action="store_true")
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            task = packet(queue, args.role)
        raw = bounded_read(local_path(ROOT, "tests/labels/p23-review.json"), 8192)
        if hashlib.sha256(raw).hexdigest() != LABEL_PIN:
            raise Blocked
        labels = json.loads(raw)
        numbers = witness(task["facts"])
        if numbers != labels["witness"]:
            raise Blocked
        if args.mode == "plan":
            result = plan_for(task)[0]
        elif args.mode == "verify-local":
            result = {"status": "verified", "numeric_witness": numbers, "claims": len(CLAIMS)}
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
        print('{"status":"blocked","code":"credit_review_evidence_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
