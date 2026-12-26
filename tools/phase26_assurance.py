"""Reproduce the fixed independent grades for Phase 26 engine controls."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assessment
from foundation import ROOT, local_path
from phase2 import Queue
from phase26_evidence import review


def main():
    queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
    with closing(queue.db):
        result = review(ROOT, lambda job: assessment.report(queue, job))
    print(json.dumps(result, sort_keys=True))
    return 0 if all(row["status"] == "verified" for row in result.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
