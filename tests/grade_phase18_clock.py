"""Grade two approved clock control jobs using labels independent of the scanner."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from assessment import report
from foundation import Blocked
from phase2 import Queue


def grade(job_report, label):
    scope = job_report["scope"]
    if (job_report["status"] != "completed" or job_report["artifact_verified"] is not True
            or scope["project"] != label["project"] or scope["manifest_sha256"] != label["manifest_sha256"]):
        raise ValueError("unverified or unexpected control")
    (scanner,) = (row for row in job_report["engine_results"] if row["tool"] == "semgrep")
    if scanner["status"] != "completed":
        raise ValueError("clock scanner incomplete")
    rows = scanner["measurements"]["checks"]
    if (sorted(row["source"] for row in rows) != sorted(scope["source_policy"]["sources"])
            or any(row["property"] != "H18-EXPLICIT-CLOCK-SOURCE" for row in rows)):
        raise ValueError("clock scanner did not cover the expected sources")
    observed = [dict(hit, source=row["source"]) for row in rows for hit in row["hits"]]
    if observed != label["findings"]:
        raise ValueError("unexpected finding or missed control")
    runtime = job_report["property_results"]
    if (len(runtime) != label["runtime_matches"] or
            any(row["status"] != "match" or row["requirement"] != "explicit-clock-release-window" for row in runtime)):
        raise ValueError("runtime observation disagrees with labels")
    return {"project": scope["project"], "job": job_report["id"], "findings": len(observed),
            "runtime_rows_matched": len(runtime), "grade": "matched"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clean_job")
    parser.add_argument("defect_job")
    args = parser.parse_args()
    labels = json.loads((ROOT / "tests/labels/p18-clock-controls.json").read_bytes())["cases"]
    queue = Queue(ROOT / "runs/queue.sqlite3")
    try:
        rows = [grade(report(queue, job), label)
                for job, label in zip((args.clean_job, args.defect_job), labels, strict=True)]
    except (Blocked, KeyError, TypeError, ValueError, OSError) as exc:
        parser.exit(1, f"Clock control grading failed ({type(exc).__name__}).\n")
    print(json.dumps({"controls": rows, "false_positives": 0, "missed_seeded_controls": 0}))


if __name__ == "__main__":
    main()
