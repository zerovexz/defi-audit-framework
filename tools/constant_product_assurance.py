"""Grade a fixed local settlement job against its approved manifest and frozen labels."""
from contextlib import closing
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assessment
from constant_product_evidence import grade
from foundation import Blocked, DiagnosticParser, local_path
from phase2 import Queue


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("--job", required=True)
    parser.add_argument("--evidence-sha256", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    try:
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            result = grade(ROOT, assessment.report(queue, args.job),
                           args.evidence_sha256, args.manifest_sha256)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "verified" else 1
    except (Blocked, ValueError, KeyError, TypeError, OSError) as exc:
        print(json.dumps({"status": "blocked", "code": str(exc) if isinstance(exc, Blocked)
                          else "pool_evidence_unavailable"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
