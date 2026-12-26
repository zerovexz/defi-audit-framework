"""Exercise generic pinned evidence ingestion for the fresh qualified System Program run."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put


def reuse():
    if sys.argv[1:] != ['--bind-approved-evidence']:
        raise Blocked('explicit_evidence_binding_required')
    original = json.loads((ROOT / 'specifications/workflows/cycle2-solana.json').read_bytes())
    saved = json.loads((ROOT / 'research/product-cycle2/acceptance/cycle2-solana.json').read_bytes())
    binding = saved['packages']['package']
    workflow = {'schema': 1, 'description': 'Reuse approved fresh System Program evidence through the generic workflow.',
        'assertions': original['assertions'],
        'packages': {'package': {'mode': 'evidence', 'job': binding['job'], 'evidence_sha256': binding['evidence_sha256']}},
        'unassessed': original['unassessed']}
    path = 'specifications/workflows/cycle3-solana-reuse.json'
    put(ROOT / path, encoded(workflow))
    result_path = ROOT / 'research/product-cycle3/solana-reuse.json'
    if result_path.exists():
        result = json.loads(result_path.read_bytes())
        args = ['workflow-report', result['id'], '--format', 'json']
    else:
        args = ['workflow', '--file', path, '--sha256', sha256((ROOT / path).read_bytes()).hexdigest(), '--execute-approved', '--format', 'json']
    command = [sys.executable, '-I', '-S', '-B', 'src/assessment.py', *args]
    output = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=30)
    if output.returncode != 2 or output.stderr:
        raise Blocked('solana_reuse_expected_global_incomplete_scope')
    result = json.loads(output.stdout)
    if (result['analysis']['status_counts'] != {'satisfied': 18}
            or result['packages']['package']['mode'] != 'evidence'
            or result['packages']['package']['job'] != binding['job']):
        raise Blocked('solana_reuse_failed')
    put(result_path, encoded(result))
    return result


if __name__ == '__main__':
    result = reuse()
    print(json.dumps({'id': result['id'], 'counts': result['analysis']['status_counts'],
                      'mode': result['packages']['package']['mode'], 'new_execution_jobs': 0}))
