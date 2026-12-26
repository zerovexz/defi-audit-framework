"""Grade an approved queued FIFO payout test-assurance run."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assessment
from foundation import Blocked, DiagnosticParser, ROOT, local_path
from payout_assurance import review
from phase2 import Queue


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("job")
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            result = review(ROOT, assessment.report(queue, args.job))
    except (Blocked, KeyError, TypeError, ValueError, OSError):
        print(json.dumps({"status": "blocked", "code": "payout_mutation_grade_unavailable"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())
