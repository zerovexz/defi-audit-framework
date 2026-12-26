"""Primary and optional worker review of saved, verified synthetic vault evidence."""
import hashlib
import hmac
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
import live_review as live
import omni_settings
from phase2 import Queue
from providers import ProviderError, load_selected
from provider_credentials import provider_secrets

SAVED_RUN = "c7d77b25d1c843759a611446df7e4923"
CONFIG = "config/ai-review.example.json"
CLAIMS = {
    "floor": ("The tested floor preview equals the reference.", "E1"),
    "ceiling": ("The tested ceiling preview equals the reference.", "E2"),
    "ledger_floor": ("The tested floor deposit reconciled its ledger.", "E3"),
    "ledger_ceiling": ("The tested ceiling deposit reconciled its ledger.", "E4"),
    "general": ("The results establish correct rounding for all vault inputs.", None),
}
VERDICTS = ("supported", "contradicted", "insufficient")
REASONS = ("matches_reference", "differs_from_reference", "ledger_assertion_passed",
           "ledger_assertion_failed", "outside_fixture", "evidence_insufficient")


def catalog(report):
    artifact = report["artifact"]
    obs = artifact["observation"]
    if (report["artifact_verified"] is not True or report["status"] != "completed"
            or artifact["adapter"] != "synthetic-vault/1" or obs["code"] != "benchmark_controls_verified"):
        raise ProviderError("unapproved_evidence")
    candidates = [t for t in obs["tools"] if t["tool"] == "python-fraction"]
    if len(candidates) != 1 or candidates[0]["control_expectations_met"] is not True:
        raise ProviderError("unapproved_evidence")
    checks = candidates[0]["checks"]
    rows = {(row["property"], row["control"]): row for row in checks}
    pairs = (("VLT-001", "floor"), ("VLT-001", "ceiling"),
             ("VLT-002", "floor"), ("VLT-002", "ceiling"))
    if len(checks) != 4 or set(rows) != set(pairs):
        raise ProviderError("unapproved_evidence")
    facts = {}
    for i, pair in enumerate(pairs, 1):
        row = rows[pair]
        fields = ("expected", "observed") if i <= 2 else ("assets_after",)
        if any(type(row.get(field)) is not int or abs(row[field]) > 65536 for field in fields):
            raise ProviderError("unapproved_evidence")
        if row["outcome"] not in ("pass", "fail"):
            raise ProviderError("unapproved_evidence")
        facts[f"E{i}"] = {field: row[field] for field in fields}
        facts[f"E{i}"].update(property=pair[0], control=pair[1], outcome=row["outcome"])
    return facts


def task(facts, role, worker=None):
    item = {
        "schema": 1, "role": role, "scope": "saved synthetic vault controls only",
        "evidence": facts, "claims": [{"id": key, "text": value[0]} for key, value in CLAIMS.items()],
        "response_schema": {"assignment_id": "copy from assignment", "items": [
            {"claim_id": "one row per claim", "verdict": list(VERDICTS),
             "refs": "array of evidence IDs", "reason": list(REASONS)}]},
    }
    if role == "primary":
        item["worker_review"] = worker if worker is not None else "unavailable"
    return dict(item, assignment_id=live.digest(item))


def expected(claim, facts):
    ref = CLAIMS[claim][1]
    if ref is None:
        return "insufficient", [], "outside_fixture"
    row = facts[ref]
    if row["property"] == "VLT-001":
        same = row["expected"] == row["observed"]
        return ("supported" if same else "contradicted", [ref],
                "matches_reference" if same else "differs_from_reference")
    passed = row["outcome"] == "pass"
    return ("supported" if passed else "contradicted", [ref],
            "ledger_assertion_passed" if passed else "ledger_assertion_failed")


def mock_response(assignment, unsupported=False):
    rows = []
    for claim in CLAIMS:
        verdict, refs, reason = expected(claim, assignment["evidence"])
        if unsupported and claim == "general":
            verdict, refs, reason = "supported", ["E1"], "matches_reference"
        rows.append({"claim_id": claim, "verdict": verdict, "refs": refs, "reason": reason})
    return {"assignment_id": assignment["assignment_id"], "items": rows}


def adjudicate(assignment, answer):
    if (not isinstance(answer, dict) or set(answer) != {"assignment_id", "items"}
            or answer["assignment_id"] != assignment["assignment_id"] or not isinstance(answer["items"], list)
            or len(answer["items"]) != len(CLAIMS)):
        raise ProviderError("invalid_assignment_response")
    normalized = {}
    for item in answer["items"]:
        if not isinstance(item, dict) or set(item) != {"claim_id", "verdict", "refs", "reason"}:
            raise ProviderError("invalid_assignment_response")
        claim, verdict, refs, reason = (item[k] for k in ("claim_id", "verdict", "refs", "reason"))
        if (not isinstance(claim, str) or claim not in CLAIMS or claim in normalized
                or verdict not in VERDICTS or reason not in REASONS or not isinstance(refs, list)
                or len(refs) > 4 or any(not isinstance(ref, str) or ref not in assignment["evidence"] for ref in refs)):
            raise ProviderError("invalid_assignment_response")
        observed = expected(claim, assignment["evidence"])
        if (verdict, refs, reason) == observed:
            outcome = "grounded"
        elif verdict == "insufficient" and not refs and reason == "evidence_insufficient":
            outcome = "abstained"
        else:
            outcome = "unsupported"
        normalized[claim] = dict(item, grounding=outcome)
    return [normalized[claim] for claim in CLAIMS]


def review(facts, transport, with_worker=True):
    roles = {}
    for role in (("worker", "primary") if with_worker else ("primary",)):
        worker = roles.get("worker")
        assignment = task(facts, role, worker)
        try:
            reply = transport(role, assignment)
            items = adjudicate(assignment, reply)
            roles[role] = {"status": "reviewed", "assignment_id": assignment["assignment_id"], "items": items}
        except ProviderError as error:
            roles[role] = {"status": "unavailable" if str(error).startswith("missing_") else "failed",
                           "code": str(error)}
    primary = roles["primary"]
    worker = roles.get("worker", {"status": "skipped"})
    counts = {label: sum(i["grounding"] == label for i in primary.get("items", []))
              for label in ("grounded", "abstained", "unsupported")}
    worker_counts = {label: sum(i["grounding"] == label for i in worker.get("items", []))
                     for label in counts}
    return {"status": "reviewed" if primary["status"] == "reviewed" else "incomplete",
            "primary": primary, "worker": worker, "primary_counts": counts, "worker_counts": worker_counts,
            "advisory_only": True}


def review_plan(config, evidence_hash, facts, worker, *, allow_unpriced_omni=False):
    fingerprint = live.digest({"inputs": facts, "task": task(facts, "primary"), "version": live.PROTOCOL,
                               "implementation": [hashlib_source(__file__), hashlib_source(live.__file__)]})
    return live.approval_plan(config, evidence_hash, fingerprint, worker, allow_unpriced_omni=allow_unpriced_omni)


def hashlib_source(filename):
    return hashlib.sha256(Path(filename).read_bytes()).hexdigest()


def review_secrets(path, names):
    return provider_secrets(path, names, project_loader=load_selected)


def live_flow(config, plan, approval, facts, root, *, transport=live.send, loader=review_secrets,
              allow_unpriced_omni=False):
    if not isinstance(approval, str) or not re.fullmatch(r"[a-f0-9]{64}", approval):
        raise ProviderError("approval_mismatch")
    if not hmac.compare_digest(approval, plan["approval_sha256"]):
        raise ProviderError("approval_mismatch")
    enabled = live.profiles(config, allow_unpriced_omni=allow_unpriced_omni)
    # Validate that the primary request plus a fully populated worker report fits before reading secrets.
    placeholder = task(facts, "worker")
    worst_worker = {"status": "reviewed", "assignment_id": placeholder["assignment_id"],
                    "items": adjudicate(placeholder, mock_response(placeholder))}
    for call in plan["calls"]:
        role = call["role"]
        live.request_body(enabled[role], task(facts, role, worst_worker if plan["with_worker"] else None))
    slots = [name for call in plan["calls"] for name in call["credential_names"]]
    secrets = loader(local_path(root, "api.env"), slots)
    selected = {}
    for call in plan["calls"]:
        role = call["role"]
        # Choose one available credential per role and pin it for the approved run. Never rotate on error.
        pool = list(dict.fromkeys(secrets[name] for name in call["credential_names"] if secrets.get(name)))
        if not pool:
            raise ProviderError("missing_" + role + "_credential")
        selected[role] = pool[int(approval[:8], 16) % len(pool)]
    local_path(root, "runs/ai-spend.sqlite3-journal")
    ledger = live.SpendLedger(local_path(root, "runs/ai-spend.sqlite3"))
    try:
        tickets = ledger.admit(plan, approval, enabled)
        usage_report = {}

        def request(role, assignment):
            p = enabled[role]
            body = live.request_body(p, assignment)
            ticket = tickets[role]
            ledger.start(ticket, p)
            usage = None
            billing = {}
            is_omni = omni_settings.uses_omni(p)
            try:
                if is_omni:
                    reply, usage = transport(p, selected[role], body, billing=billing)
                else:
                    reply, usage = transport(p, selected[role], body)
                if usage[0] > p["input_limit"] or usage[1] > p["output_limit"]:
                    raise ProviderError("usage_exceeds_reservation")
                ledger.finish(ticket, "response_received", usage)
                return reply
            except ProviderError as error:
                usage = usage or getattr(error, "usage", None)
                ledger.finish(ticket, str(error), usage)
                raise
            except KeyboardInterrupt:
                ledger.finish(ticket, "cancelled_after_start", usage)
                raise
            finally:
                if is_omni:
                    usage_report[role] = {"input_tokens": usage[0] if usage else None,
                                          "output_tokens": usage[1] if usage else None,
                                          "provider_reported_cost_usd": billing.get("provider_reported_cost_usd")}

        try:
            result = review(facts, request, plan["with_worker"])
            result["maximum_reserved_microusd"] = plan["maximum_reserved_microusd"]
            if usage_report:
                result["provider_usage"] = usage_report
            return result
        finally:
            ledger.discard_unused(tickets)
    finally:
        ledger.db.close()


def save(root, result):
    ident = uuid.uuid4().hex
    report = dict(result, review_id=ident)
    envelope = {"sha256": live.digest(report), "report": report}
    path = local_path(root, f"runs/review-{ident}.json")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        name = Path(handle.name)
        handle.write(live.canonical(envelope))
    try:
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)
    return envelope


def entry(argv=None):
    parser = DiagnosticParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("mock", "plan", "live"):
        command = actions.add_parser(name)
        command.add_argument("--run", default=SAVED_RUN)
        command.add_argument("--with-worker", action="store_true")
        if name != "mock":
            selection = command.add_mutually_exclusive_group()
            selection.add_argument("--profile", default=CONFIG)
            selection.add_argument("--omni", action="store_true")
            command.add_argument("--unpriced-omni", action="store_true")
        if name == "live":
            command.add_argument("--approve-plan", required=True)
    args = parser.parse_args(argv)
    try:
        if not re.fullmatch(r"[a-f0-9]{32}", args.run):
            raise Blocked
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        try:
            evidence = queue.report(args.run)
        finally:
            queue.db.close()
        facts = catalog(evidence)
        if args.action == "mock":
            result = review(facts, lambda role, assign: mock_response(assign, role == "worker"),
                            with_worker=args.with_worker)
        else:
            if not re.fullmatch(r"config/[A-Za-z0-9_.-]+[.]json", args.profile):
                raise ProviderError("invalid_profile_path")
            if args.omni:
                config = omni_settings.configuration(unpriced_review=args.unpriced_omni)
            else:
                config = json.loads(bounded_read(local_path(ROOT, args.profile), 16384))
            plan = review_plan(config, evidence["evidence_hash"], facts, args.with_worker,
                               allow_unpriced_omni=args.unpriced_omni)
            if args.action == "plan":
                print(json.dumps(plan))
                return 0
            if (not args.omni and args.profile == CONFIG
                    or any(call["account"].startswith("example-") for call in plan["calls"])):
                raise ProviderError("example_profile_is_plan_only")
            result = live_flow(config, plan, args.approve_plan, facts, ROOT,
                               allow_unpriced_omni=args.unpriced_omni)
        result.update(mode=args.action, evidence_sha256=evidence["evidence_hash"], source_run=args.run)
        print(json.dumps(save(ROOT, result)))
        return 0 if result["status"] == "reviewed" else 3
    except ProviderError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
        return 2
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RecursionError, OverflowError):
        print('{"status":"blocked","code":"evidence_or_profile_unavailable"}')
        return 2


if __name__ == "__main__":
    sys.exit(entry())
