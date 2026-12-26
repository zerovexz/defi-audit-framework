"""Recheck both isolated reward epoch exports and the independent Fraction labels."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import assessment
from foundation import Blocked, DiagnosticParser, ROOT, local_path
from phase2 import Queue
import reward_epochs_evidence


if __name__ == '__main__':
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument('--job')
    parser.add_argument('--evidence-sha256')
    args = parser.parse_args()
    try:
        if bool(args.job) != bool(args.evidence_sha256):
            raise Blocked('reward_job_and_digest_required')
        queue = Queue(local_path(ROOT, 'runs/queue.sqlite3'))
        with closing(queue.db):
            result = (reward_epochs_evidence.grade(ROOT, assessment.report(queue, args.job), args.evidence_sha256)
                      if args.job else reward_epochs_evidence.published(ROOT, lambda job: assessment.report(queue, job)))
        print(json.dumps(result, sort_keys=True))
        if result['status'] != 'verified':
            sys.exit(2)
    except (Blocked, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'blocked', 'code': str(exc) if isinstance(exc, Blocked) else 'reward_grade_unavailable'}))
        sys.exit(2)
