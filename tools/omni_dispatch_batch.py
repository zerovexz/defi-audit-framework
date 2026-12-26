"""Sequentially dispatch explicit authorized packets; stop on any failed or rate-limited job."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from foundation import Blocked
import omni_opencode_delegate as delegate


def dispatch(names):
    for name in names:
        path = delegate.BASE / 'receipts' / (name + '.json')
        if path.exists():
            receipt = json.loads(path.read_bytes())
        else:
            receipt = delegate.run(name)
        print(json.dumps({'id': name, 'status': receipt.get('status'), 'usage': receipt.get('usage')}), flush=True)
        if receipt.get('status') != 'completed':
            raise Blocked('batch_stopped_no_retry_or_key_fallback ' + name)


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] != '--execute-authorized':
        raise Blocked('explicit_authorized_packet_ids_required')
    dispatch(sys.argv[2:])
