"""Grade the three-run isolated Mutmut acceptance pilot."""
from contextlib import closing
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import assessment
from foundation import Blocked, DiagnosticParser, ROOT, local_path
from mutmut_assurance import RUNS, grade
from phase2 import Queue


def main():
    try:
        queue = Queue(local_path(ROOT, 'runs/queue.sqlite3'))
        with closing(queue.db):
            result = grade(ROOT, {job: assessment.report(queue, job) for job in RUNS})
        print(json.dumps(result, sort_keys=True))
        return 0
    except (Blocked, KeyError, OSError, TypeError, ValueError):
        print('{"status":"blocked","code":"mutmut_acceptance_unavailable"}')
        return 2


if __name__ == '__main__':
    parser = DiagnosticParser(description=__doc__)
    parser.parse_args()
    sys.exit(main())
