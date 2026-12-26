"""Retain current code/test hashes, complete regression logs and explicit WSL results."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put

BASE = ROOT / 'research/omni-resumed/validation'


def run():
    results = {}
    for name, arguments in [('host', ['-m', 'unittest', 'discover', '-s', 'tests', '-v']),
                            ('wsl', ['tests/test_vault.py', '--wsl'])]:
        start = perf_counter()
        command = [sys.executable, '-I', '-S', '-B', *arguments]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=240)
        log = result.stdout + result.stderr
        put(BASE / (name + '.log'), log)
        found = re.search(rb'Ran (\d+) tests in ([\d.]+)s', log)
        if result.returncode != 0 or not found:
            raise Blocked('resumed_validation_failed ' + name)
        skipped = re.search(rb'OK \(skipped=(\d+)\)', log)
        skips = int(skipped[1]) if skipped else 0
        results[name] = {'command': command, 'discovered': int(found[1]), 'passed': int(found[1]) - skips,
            'skipped': skips, 'seconds': float(found[2]), 'exit_code': result.returncode,
            'log_sha256': sha256(log).hexdigest(), 'launcher_seconds': round(perf_counter() - start, 3)}
        print(json.dumps({name: results[name]}), flush=True)
    paths = ['src/package_compatibility.py', 'src/external_engineering.py', 'src/reviewed_candidates.py',
        'tools/defensive_coverage.py', 'tests/test_candidate_consumer_review.py', 'tests/test_omni_resumed.py',
        'tools/omni_opencode_delegate.py', 'tools/omni_benchmark.py']
    results['implementation_sha256'] = {path: sha256((ROOT / path).read_bytes()).hexdigest() for path in paths}
    results['review_regression_before_fix'] = {'test': 'test_top_level_veto_is_preserved', 'failed': True,
        'reason': 'Overall reject with an accepted per-requirement decision did not raise Blocked.',
        'after_fix': 'same test passes; overall acceptance and per-requirement acceptance are both mandatory'}
    put(BASE / 'index.json', encoded(results))
    return results


if __name__ == '__main__':
    run()
