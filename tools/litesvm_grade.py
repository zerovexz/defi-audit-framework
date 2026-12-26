"""Verify the published transfer or a fresh repeat with a specified evidence digest."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import assessment
from foundation import DiagnosticParser, ROOT, local_path
from litesvm_evidence import grade, published
from phase2 import Queue


if __name__ == '__main__':
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument('--job')
    parser.add_argument('--evidence-sha256')
    args = parser.parse_args()
    if (args.job is None) != (args.evidence_sha256 is None):
        parser.error('supply both job and digest')
    try:
        queue = Queue(local_path(ROOT, 'runs/queue.sqlite3'))
        with closing(queue.db):
            if args.job is None:
                result = published(ROOT, lambda job: assessment.report(queue, job))
            else:
                result = grade(ROOT, assessment.report(queue, args.job), args.job, args.evidence_sha256)
        print(json.dumps(result, sort_keys=True))
    except (OSError, TypeError, KeyError, ValueError):
        print('{"status":"blocked","code":"litesvm_grade_unavailable"}')
        sys.exit(2)
