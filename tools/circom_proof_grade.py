"""Grade both published Circom proof jobs or one fresh job with its evidence digest."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import assessment
from circom_proof_evidence import grade, published
from foundation import Blocked, DiagnosticParser, ROOT, local_path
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
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'blocked', 'code': str(exc) if isinstance(exc, Blocked) else 'proof_grade_unavailable'}))
        sys.exit(2)
