"""Grade the offline Staticcheck control against independent, local labels."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from assessment import report
from foundation import Blocked
from phase2 import Queue


def grade(job_report, labels):
    scope = job_report["scope"]
    approval = scope["go_package"]
    if (job_report["status"] != "completed" or job_report["artifact_verified"] is not True
            or scope["project"] != labels["project"] or approval["sha256"] != labels["manifest_sha256"]):
        raise ValueError("unverified control")
    (scanner,) = (row for row in job_report["engine_results"] if row["tool"] == "staticcheck")
    if scanner["status"] != "completed":
        raise ValueError("incomplete static analysis")
    rows = scanner["measurements"]["checks"]
    hits = {row["source"]: row["hits"] for row in rows if row["property"] == "P19-GO-ASSIGNMENT-USED"}
    if len(hits) != len(rows) or hits != labels["expected"]:
        raise ValueError("unexpected finding or missed control")
    return {"job": job_report["id"], "controls": len(rows), "findings": sum(map(len, hits.values())),
            "false_positives": 0, "missed_seeded_controls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job")
    args = parser.parse_args()
    queue = Queue(ROOT / "runs/queue.sqlite3")
    try:
        labels = json.loads((ROOT / "tests/labels/p19-go-controls.json").read_bytes())
        result = grade(report(queue, args.job), labels)
    except (Blocked, KeyError, TypeError, ValueError, OSError) as exc:
        parser.exit(1, f"Go control grading failed ({type(exc).__name__}).\n")
    finally:
        queue.db.close()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
