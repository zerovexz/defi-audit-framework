"""Run explicit new assignment IDs sequentially through the unchanged shared slot."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'),str(ROOT/'tools')]
import omni_opencode_delegate


if __name__ == '__main__':
    for name in sys.argv[1:]:
        receipt = omni_opencode_delegate.run(name)
        print(json.dumps({'assignment':name,'status':receipt['status'],
                          'provider':receipt['provider'],'elapsed_seconds':receipt['elapsed_seconds']}),flush=True)
