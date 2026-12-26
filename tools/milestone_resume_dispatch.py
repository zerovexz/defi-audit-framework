"""Retain the interrupted assignment and dispatch a separately identified recovery."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import omni_opencode_delegate as delegate
from omni_dispatch_batch import dispatch


def prepare():
    original = 'ms-weighted-implementation'
    marker = delegate.BASE / 'dispatches' / (original + '.json')
    receipt_path = delegate.BASE / 'receipts' / (original + '.json')
    if not receipt_path.exists():
        receipt = json.loads(marker.read_bytes())
        work = Path(__import__('os').environ['LOCALAPPDATA']) / 'Temp/opencode' / ('omni-' + original)
        telemetry = delegate.session_telemetry(work / 'data/opencode/opencode.db')
        if any(row.get('finish') == 'stop' for row in telemetry.get('messages', [])):
            raise Blocked('terminal_response_requires_recovery')
        receipt.update(status='incomplete', code='parent_shell_deadline_120_seconds', session_telemetry=telemetry,
            usage=[row.get('tokens') for row in telemetry.get('messages', [])],
            finished_utc=datetime.now(timezone.utc).isoformat(),
            note='No matching standalone worker process remained after shell termination; original assignment was not resubmitted.')
        put(receipt_path, encoded(receipt))
    lock = ROOT / 'runs/omni-shared-generation.lock'
    if lock.exists():
        if lock.read_text() != original:
            raise Blocked('unexpected_shared_generation_lock')
        lock.unlink()
    packet = json.loads((delegate.BASE / 'packets' / (original + '.json')).read_bytes())
    packet['id'] = original + '-recovery'
    packet['recovery_context'] = {'original_assignment': original,
        'original_receipt_sha256': sha256(receipt_path.read_bytes()).hexdigest(),
        'reason': 'Launcher shell terminated prematurely; no implementation response was obtained.'}
    put(delegate.BASE / 'packets' / (packet['id'] + '.json'), encoded(packet))
    return packet['id']


if __name__ == '__main__':
    if sys.argv[1:] != ['--execute-authorized']:
        raise Blocked('explicit_authorized_dispatch_required')
    dispatch(['ms-solana-code-review', prepare()])
