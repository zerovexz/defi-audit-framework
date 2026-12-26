"""Reproduce the Phase 25 independently graded portfolio and feature closures."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assessment
from foundation import Blocked, DiagnosticParser, ROOT, local_path
from phase2 import Queue
import sensitivity_assurance
import verification_phase25


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            def read_job(job):
                return assessment.report(queue, job)
            result = verification_phase25.review(ROOT, read_job)
            result["model_closures"] = {sensitivity_assurance.REQUIREMENT: sensitivity_assurance.review(ROOT, read_job)}
        if not args.details:
            result.pop("analysis")
        print(json.dumps(result, sort_keys=True))
        return 0 if not result["differences"] and all(row["matched"] == row["expected"]
                                                        for row in result["reference"].values()) else 1
    except (Blocked, ValueError, OSError, TypeError, KeyError) as error:
        print(json.dumps({"status": "blocked", "code": str(error) if isinstance(error, Blocked)
                          else "phase25_evidence_unavailable"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
