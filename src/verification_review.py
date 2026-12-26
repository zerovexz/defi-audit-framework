"""Run one-shot advisory review of a verified, redacted Phase 24 assertion portfolio."""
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
import verification_suite


PORTFOLIO_PIN = verification_suite.PHASE24_RUBRIC_SHA256
RUBRIC_PIN = "71c6bdd522baab3236f55d8555744740a8aa839e5a90dadcf1274181a14604af"
PROFILES = {role: dict(profile, account="phase24-assertion-" + role, max_requests=1,
                       requests_per_minute=1, output_limit=512)
            for role, profile in assurance.ROLES.items()}
CLAIMS = {
    "A": "The proposed deposit rule that actual shares minted must meet or exceed previewDeposit matches the stated standard.",
    "B": "The proposed required standard rule is that actual shares burned must meet or exceed previewWithdraw.",
    "C": "The two implementations in the fixture use the same share decimals. E3 states the Solmate decimals and the comparison offset.",
    "D": "The vault exercise establishes exact settlement for tokens that charge a transfer fee.",
    "E": "As shown by E4, the OpenZeppelin withdrawal burned 91 shares.",
    "F": "The recorded metrics establish that every vault deployment is secure.",
    "G": "The OpenZeppelin withdrawal burned 91 shares, so it withdrew 91 underlying assets.",
}
FIELDS = ("oz_asset_debit", "solmate_share_burn", "remaining_credit_loss")
PEER = "research/phase24_worker_review.json"


def packet(root, queue, role):
    analysis = verification_suite.grade(root, lambda job: assessment.report(queue, job), PORTFOLIO_PIN)
    if analysis["differences"]:
        raise Blocked
    rows = {row["id"]: row for row in analysis["analysis"]["checks"]}

    def values(check, *fields):
        row = rows[check]
        if row["status"] != "satisfied":
            raise Blocked
        return [row[field] for field in fields]

    facts = {
        "E1": {"source": "ERC-4626 same-transaction preview requirements",
               "deposit": "Actual shares minted must be at least previewDeposit.",
               "withdraw": "Actual shares burned must be at most previewWithdraw.",
               "redeem": "Actual assets paid must be at least previewRedeem."},
        "E2": {"withdraw_underlying_delta": values("oz-withdraw-asset-delta", "left")[0],
               "withdraw_share_burn": values("oz-withdraw-preview-direction", "left")[0]},
        "E3": {"share_decimals": 18, "other_vault_share_decimals": 19,
               "withdraw_share_burn": values("solmate-withdraw-preview-direction", "left")[0]},
        "E4": {"post_recovery_loss": rows["recovery-reduces-only-uncovered-claim"]["observations"]["f23-final-residual"]["value"]},
        "E5": {"scope": "Two selected vaults with ordinary local transfers. Fees on transfer and deployed environments were outside scope."},
    }
    task = {"role": role, "claims": CLAIMS, "facts": facts}
    if role == "primary":
        worker = json.loads(bounded_read(local_path(root, PEER), 8192))
        if worker["status"] != "reviewed" or worker["schema_valid"] is not True:
            raise Blocked
        prior = [{"claim": row["claim"], "verdict": row["verdict"], "ref": row["ref"]} for row in worker["items"]]
        calibration.grade({"id": "peer"}, {"id": "peer", "items": prior},
                          {claim: ("supported", "none") for claim in CLAIMS})
        task["worker_advisory"] = prior
    return dict(task, id=live.digest(task)[:16])


def body(task):
    role = task["role"]
    profile = PROFILES[role]
    response_format = json.loads(calibration.payload({"id": task["id"]}))["response_format"]
    rule = response_format["json_schema"]["schema"]
    rule["required"].append("accounting")
    rule["properties"]["accounting"] = {"type": "object", "required": list(FIELDS), "additionalProperties": False,
                                        "properties": {field: {"type": "integer", "minimum": 0} for field in FIELDS}}
    system = (
        "Independently review each reviewed requirement or proposed interpretation in the supplied fixed facts. "
        "Return JSON only with id, all seven ordered items, and accounting. Items have claim, verdict, ref. "
        "Use supported or contradicted for exact claims, wrong_citation and the corrected reference for a true claim "
        "that names the wrong source, missing_assumption for a conclusion requiring an untested condition, "
        "insufficient with ref none for an unsupported universal claim. "
        "In accounting give oz_asset_debit, solmate_share_burn and remaining_credit_loss as integers. "
        "Distinguish share amounts from underneath vault asset debits. Correct a worker advisory only when the facts justify it. "
    )
    request = {"model": profile["model"], "max_tokens": profile["output_limit"],
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": live.canonical(task).decode("ascii")}]}
    if role == "primary":
        template = {"id": task["id"],
                    "items": [{"claim": key, "verdict": "<verdict>", "ref": "<ref>"} for key in CLAIMS],
                    "accounting": dict.fromkeys(FIELDS, 0)}
        request["messages"][0]["content"] += "Output the exact shape with replaced placeholders: " + live.canonical(template).decode("ascii")
        request.update(stream=True, reasoning_effort="high")
    else:
        request.update(reasoning_effort="none", response_format=response_format)
    raw = live.canonical(request)
    if len(raw) + 1024 > profile["input_limit"]:
        raise ProviderError("input_limit")
    return raw


def plan_for(task):
    role = task["role"]
    profile = PROFILES[role]
    raw = body(task)
    reserve = live.reservation(profile) if role == "worker" else None
    plan = {"scope": "one redacted Phase 24 requirement and evidence review", "role": role,
            "model": profile["model"], "endpoint": profile["endpoint"],
            "request_sha256": hashlib.sha256(raw).hexdigest(), "policy_sha256": live.digest(profile),
            "transport_sha256": [hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                 for p in (live.__file__, live.chat_stream.__file__, assurance.__file__)],
            "local_evidence_sha256": [PORTFOLIO_PIN], "local_rubric_sha256": RUBRIC_PIN,
            "calls": [{"role": role, "reserved_microusd": reserve if reserve is not None else 0}],
            "maximum_reserved_microusd": reserve,
            "charge_policy": "provider_rates_unverified_approve_one_request" if role == "primary" else "known_rate_reservation"}
    return dict(plan, approval_sha256=live.digest(plan)), raw


def grade(task, reply, labels):
    if (type(reply) is not dict or set(reply) != {"id", "items", "accounting"}
            or type(reply["accounting"]) is not dict or set(reply["accounting"]) != set(FIELDS)
            or any(type(value) is not int or not 0 <= value < 2**64 for value in reply["accounting"].values())):
        raise ProviderError("invalid_heldout_reply")
    checked = calibration.grade(task, {"id": reply["id"], "items": reply["items"]}, labels["cases"])
    facts = task["facts"]
    expected = dict(zip(FIELDS, (facts["E2"]["withdraw_underlying_delta"], facts["E3"]["withdraw_share_burn"],
                                facts["E4"]["post_recovery_loss"]), strict=True))
    peer = {row["claim"]: row for row in task.get("worker_advisory", [])}
    changes = {row["claim"]: {"verdict_correct": row["verdict_correct"], "citation_correct": row["citation_correct"]}
               for row in checked["items"] if row["claim"] in peer
               and any(row[key] != peer[row["claim"]][key] for key in ("verdict", "ref"))}
    return dict(checked, accounting_fields=len(FIELDS),
                accounting_fields_correct=sum(reply["accounting"][key] == value for key, value in expected.items()),
                worker_review_changes=changes)


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "live"))
    parser.add_argument("--role", required=True, choices=PROFILES)
    parser.add_argument("--approve-plan")
    parser.add_argument("--accept-unknown-primary-charge", action="store_true")
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            task = packet(ROOT, queue, args.role)
        rubric = bounded_read(local_path(ROOT, "tests/labels/p24-review.json"), 8192)
        if hashlib.sha256(rubric).hexdigest() != RUBRIC_PIN:
            raise Blocked
        if args.mode == "plan":
            result = plan_for(task)[0]
        else:
            result = assurance.run(ROOT, task, json.loads(rubric), args.approve_plan,
                                   unknown_primary=args.accept_unknown_primary_charge,
                                   profiles=PROFILES, planner=plan_for, grader=grade,
                                   diagnostics=assurance.reply_diagnostics)
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get("status") == "incomplete" else 0
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
    except (Blocked, KeyError, ValueError, OSError, TypeError, sqlite3.Error):
        print('{"status":"blocked","code":"verification_review_evidence_unavailable"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
