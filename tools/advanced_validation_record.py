"""Retain current focused-test bytes and explicitly attributed prior shell observations."""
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
from advanced_acceptances import reviewed
import defensive_knowledge


def record():
    base = ROOT / 'research/advanced-program/validation'
    command = [sys.executable, '-I', '-S', '-B', '-m', 'unittest', 'discover', '-s', 'tests',
               '-p', 'test_advanced_bridge_evidence.py']
    result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=60)
    put(base / 'bridge-tests-v2.stdout', result.stdout)
    put(base / 'bridge-tests-v2.stderr', result.stderr)
    if result.returncode != 0 or b'Ran 6 tests' not in result.stderr or b'\nOK\n' not in result.stderr.replace(b'\r\n', b'\n'):
        raise Blocked('bridge_focused_validation_failed')
    for name in ('adv-register-v2-independent-review', 'adv-model-engine-integration-review',
                 'adv-bridge-recovery-runtime-review'):
        reviewed(name)
    index, records, _ = defensive_knowledge.load(ROOT)
    files = [path for directory in ('src', 'tests') for path in sorted((ROOT / directory).glob('*.py'))]
    sources = {path.relative_to(ROOT).as_posix(): sha256(path.read_bytes()).hexdigest() for path in files}
    baseline = json.loads((ROOT / 'research/omni-resumed/packets/adv-engine-candidate-review.json').read_bytes())
    preserved = {}
    for path in ('tools/package_worker.py', 'tools/phase26_engines.py', 'tools/circom_proof_worker.py',
                 'tools/curve_fee_worker.py'):
        pin = baseline['files'][path]['sha256']
        if sha256((ROOT / path).read_bytes()).hexdigest() != pin:
            raise Blocked('historical_engine_bytes_changed ' + path)
        preserved[path] = pin
    value = {'schema': 1, 'source': 'Observed OpenCode shell results plus the focused command executed by this recorder.',
             'host_discovery': {'command': 'python -I -S -B -m unittest discover -s tests -p test_*.py',
                'run': 472, 'passed': 467, 'skipped': 5, 'seconds': 50.721, 'exit_code': 0,
                'evidence_kind': 'shell_observation_transcribed_from_tool_result',
                'raw_child_stream_retained_here': False},
             'explicit_wsl': {'command': 'python -I -S -B tests/test_vault.py --wsl',
                'run': 5, 'passed': 5, 'seconds': 33.847, 'exit_code': 0,
                'evidence_kind': 'shell_observation_transcribed_from_tool_result',
                'raw_child_stream_retained_here': False},
             'bridge_focused': {'command': command, 'exit_code': result.returncode, 'run': 6, 'passed': 6,
                'stdout_sha256': sha256(result.stdout).hexdigest(), 'stderr_sha256': sha256(result.stderr).hexdigest(),
                'evidence_kind': 'captured_child_process_result'},
             'trusted_retrieval': {'review': index['review']['id'], 'records': len(records),
                'default_eligible': 32, 'secondary_opt_in': 37},
             'historical_engine_bytes_unchanged': preserved, 'source_files_after_validation': sources,
             'workspace_source_control': 'Workspace has no Git repository; changes remain local and unpublished.',
             'limits': ['Test totals are regression observations, not security-coverage percentages.',
                        'Full host and WSL stream summaries are explicitly transcribed observations; only the focused child streams are captured by this script.']}
    put(base / 'continuation-v2.json', encoded(value))
    return {key: value[key] for key in ('host_discovery', 'explicit_wsl', 'bridge_focused', 'trusted_retrieval')}


if __name__ == '__main__':
    print(json.dumps(record()))
