"""Grade a saved job for the fixed vault strategy unwind fixture."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assessment
from astra_vault_evidence import grade
from foundation import Blocked, DiagnosticParser, ROOT, local_path
from phase2 import Queue


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--job", required=True)
    parser.add_argument("--evidence-sha256", required=True)
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            result = grade(ROOT, assessment.report(queue, args.job), args.evidence_sha256)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "verified" else 1
    except (Blocked, ValueError, KeyError, TypeError, OSError) as exc:
        print(json.dumps({"status": "blocked", "code": str(exc) if isinstance(exc, Blocked)
                          else "withdrawal_evidence_unavailable"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
