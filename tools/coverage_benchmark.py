"""Regrade approved saved benchmarks with their separately stored labels."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assessment
import evaluation
from foundation import Blocked, DiagnosticParser, bounded_read, local_path
from phase2 import Queue


MANIFEST = "research/phase21_benchmark_jobs.json"
PHASE10 = {
    "p10-rewards": "db1794eb924dec9c3515fb37ce024f93171d9db0319022301f954dd25b5654c0",
    "p10-vault": "9b6fdb094da3530b3d30cc0d0c0c513e8cb15b6d902e8af21c62b43bcc260cca",
    "p10-lending": "1b4444dbd952c09a7f08f79400fb2dbb0f58d4773e73696712c2f4e34a389fa8",
    "p10-governance": "d5906bed87a7fd891e44b2ebca864b8632254af5cae2b0453e158d88293ea767",
    "p10-amm": "ec576ff4600c4e65f4d0162ef4edc0fa455ea93b9b91e859203e4be5d063dfd2",
}
VYPER_TESTS = {"test_InitializedNonempty()", "test_ExactShares()", "test_FractionRoundsDown()",
               "test_EmptyAssetBalanceRejected()", "test_UnrepresentedBackingRejected()", "test_AssetInputWidthRejected()"}
METRICS = ("verified_correct_rows", "detected_seeded_discrepancies", "false_positives",
           "missed_seeded_discrepancies", "unassessed")


def load(root, path):
    return json.loads(bounded_read(local_path(root, path), 32768))


def score_cases(expected, actual):
    """Count exact defect locations. A missing observation stays unassessed."""
    if set(actual) - set(expected):
        raise Blocked
    totals = dict.fromkeys(METRICS, 0)
    for name, labels in expected.items():
        row = actual.get(name)
        if row is None:
            totals["unassessed"] += 1
            continue
        target, got = Counter(labels), Counter(row)
        totals["detected_seeded_discrepancies"] += sum((target & got).values())
        totals["false_positives"] += sum((got - target).values())
        totals["missed_seeded_discrepancies"] += sum((target - got).values())
        totals["verified_correct_rows"] += int(not target and not got)
    return totals


def verified_reports(jobs, read_report):
    expected = {*PHASE10, "p17-vyper-preview-v2", "p17-vyper-rounding-control-v2",
                "p18-hardhat-window", "p18-hardhat-clock-control", "p19-go-ledger"}
    if set(jobs) != expected:
        raise Blocked
    reports = {}
    for project, approved in jobs.items():
        if not re.fullmatch(r"[a-f0-9]{32}", approved["job"]):
            raise Blocked
        row = read_report(approved["job"])
        if (row.get("artifact_verified") is not True or row["evidence_hash"] != approved["sha256"]
                or row["scope"]["project"] != project):
            raise Blocked
        reports[project] = row
    return reports


def records(report, tool, prop, *, allow_mismatch=False):
    for engine in report["engine_results"]:
        if engine["tool"] == tool and (engine["status"] == "completed" or
                                      (allow_mismatch and engine.get("code") == "vyper_controls_disagree")):
            return [row for row in engine["measurements"].get("checks", []) if row["property"] == prop]
    return []


def vyper(root, reports):
    labels = load(root, "tests/labels/p17-vyper-controls.json")["cases"]
    names = ("p17-vyper-preview-v2", "p17-vyper-rounding-control-v2")
    expected_failures = {}
    actual = {}
    for name, label in zip(names, labels, strict=True):
        report = reports[name]
        if report["scope"]["vyper_package"]["sha256"] != label["manifest_sha256"]:
            raise Blocked
        expected_failures[name] = set(label["expected_failed_tests"])
        rows = records(report, "vyper-admitted", "E16-VYPER-SHARE-PREVIEW", allow_mismatch=True)
        if len(rows) != len({row["control"] for row in rows}):
            raise Blocked
        for row in rows:
            if type(row["matched"]) is bool:
                actual[(name, row["control"])] = [] if row["matched"] else [row["control"]]
    if any(failures - VYPER_TESTS for failures in expected_failures.values()):
        raise Blocked
    expected = {(name, case): [case] if case in failures else []
                for name, failures in expected_failures.items() for case in VYPER_TESTS}
    return score_cases(expected, actual)


def locations(rows):
    return [(row["rule"], row["line"], row["column"]) for row in rows]


def scan(root, reports, name):
    if name == "semgrep":
        labels = load(root, "tests/labels/p18-clock-controls.json")["cases"]
        batches = [(row, {source: [hit for hit in row["findings"] if hit["source"] == source]
                          for source in ("contracts/vault/ReleaseWindow.sol", "contracts/shared/TickRange.sol")})
                   for row in labels]
        prop = "H18-EXPLICIT-CLOCK-SOURCE"
    else:
        label = load(root, "tests/labels/p19-go-controls.json")
        batches = [(label, label["expected"])]
        prop = "P19-GO-ASSIGNMENT-USED"
    expected, actual = {}, {}
    for label, files in batches:
        project = label["project"]
        source = reports[project]
        scope = source["scope"]
        pin = scope["manifest_sha256"] if name == "semgrep" else scope["go_package"]["sha256"]
        if pin != label["manifest_sha256"]:
            raise Blocked
        expected.update({(project, path): locations(hits) for path, hits in files.items()})
        rows = records(source, name, prop)
        if len(rows) != len({row["source"] for row in rows}):
            raise Blocked
        actual.update({(project, row["source"]): locations(row["hits"]) for row in rows})
    return score_cases(expected, actual)


def advisory(root):
    receipt = assessment.provider_receipt(root)
    if not receipt:
        raise Blocked
    labels = load(root, "tests/labels/p19-evidence-controls.json")["cases"]
    rows = {}
    for role, key in (("primary", "primary_calibration"), ("worker", "evidence_calibration")):
        result = receipt[key]
        claims = {item["claim"]: item for item in result["items"]}
        if (result["status"] != "reviewed" or result["schema_valid"] is not True
                or len(claims) != len(result["items"]) or set(claims) != set(labels)):
            raise Blocked
        rows[role] = {
            "verdicts_correct": sum(claims[key]["verdict"] == label[0] for key, label in labels.items()),
            "citations_correct": sum(claims[key]["ref"] == label[1] for key, label in labels.items()),
            "claims": len(labels),
            "unsupported_rejected": sum(label[0] != "supported" and claims[key]["verdict"] != "supported"
                                       for key, label in labels.items()),
            "disagreements": [key for key, label in labels.items() if claims[key]["verdict"] != label[0]],
            "verified_accounting_fields_in_saved_receipt": result["accounting_fields_correct"],
            "added_deterministic_evidence": 0,
            "source": "Phase 20 live receipt",
        }
    return rows


def review(root, reports):
    phase10 = Counter()
    for name, pin in PHASE10.items():
        entry = evaluation.score(root, reports[name], name, pin)
        phase10.update({key: entry[key] for key in METRICS})
    unsupported = (
        ("p10-vault", "Fee-on-transfer or rebasing behavior in the named vault assessment."),
        ("p17-vyper-preview-v2", "External token-transfer accounting in the pure share preview."),
        ("p18-hardhat-window", "Trustworthiness of a deployed clock source."),
        ("p19-go-ledger", "Runtime accounting behavior beyond the selected unused-assignment rule."),
    )
    for name, _ in unsupported:
        if reports[name]["evidence_policy"]["property_status_outside_scope"] != "unsupported":
            raise Blocked
    return {
        "recorded_measurement": dict(phase10),
        "vyper_seeded_runtime": vyper(root, reports),
        "semgrep_source_policy": scan(root, reports, "semgrep"),
        "staticcheck_source_policy": scan(root, reports, "staticcheck"),
        "scope_exclusions": [{"scope": name, "check": prop, "status": "unsupported"} for name, prop in unsupported],
        "saved_live_ai_advisory": advisory(root),
        "live_calls": 0,
    }


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--jobs", default=MANIFEST)
    args = parser.parse_args()
    if not re.fullmatch(r"(?:research|runs)/[a-z][a-z0-9_-]*\.json", args.jobs):
        parser.error("Use a job manifest under research/ or runs/.")
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            jobs = load(ROOT, args.jobs)
            result = review(ROOT, verified_reports(jobs, lambda job: assessment.report(queue, job)))
    except (Blocked, KeyError, TypeError, ValueError, OSError):
        parser.exit(2, "Verified benchmark grading was unavailable.\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
