"""Capture current regression streams and preserve earlier validation identities and grading keys."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding, reviewed
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import defensive_knowledge
import curated_history

BASE = ROOT / 'research/advanced-program/validation'
KEYS = {'tests/labels/product-workflow-evaluation.json': '7bfe5e107edc94a19f531cecb6dabfff8e4e9c8dd363c0452efb11ead9fc12d9',
        'tests/labels/product-cycle3-evaluation.json': '5beacf5eee003fbf081bf817c714b55638afabf201500b2a4eb9ec929d677548',
        'tests/labels/milestone-evaluation.json': '0f1b9cc460d4c733f5573b4eb77aa51c5bba3eba4aa7915f9461cefe695e5c67'}
REVIEWS = ('adv-register-v2-independent-review', 'adv-model-engine-integration-review',
           'adv-bridge-recovery-runtime-review', 'adv-stableswap-shock-runtime-review',
           'adv-bridge-direct-book-runtime-review', 'adv-history-corrected-supplement-adjudication',
           'adv-history-supplement-pinned-integration-v2', 'adv-batch4-durable-runtime-review',
           'adv-batch4-cpi-runtime-review', 'adv-batch4-stable-runtime-review',
           'adv-financial-criterion-concentrated-v4', 'adv-financial-criterion-cohort-v4',
           'adv-register-cpi-evidence-v4b', 'adv-heldout-source-key-review',
           'adv-token-base-captured-runtime-v4', 'adv-continuation-v4-integration')


def inputs():
    selected = [path for directory in ('src', 'tests', 'tools', 'references')
                for path in sorted((ROOT / directory).rglob('*'))
                if path.is_file() and path.suffix in ('.py', '.sh')]
    selected += [ROOT / path for path in KEYS]
    selected += [ROOT / path for path in ('knowledge/defensive/index.json',
                 'knowledge/defensive/incidents-adjudicated.json', 'knowledge/defensive/sources.json',
                 curated_history.INDEX, curated_history.PAYLOAD,
                 'fixtures/advanced-token-base/harness.rs',
                 'fixtures/advanced-sbf-cpi/harness.rs', 'fixtures/solana-native/Cargo.toml',
                 'fixtures/solana-native/Cargo.lock')]
    return {path.relative_to(ROOT).as_posix(): sha256(path.read_bytes()).hexdigest() for path in selected}


def run(label, name, arguments):
    command = [sys.executable, '-I', '-S', '-B', *arguments]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=240)
    directory = BASE / label
    for stream in ('stdout', 'stderr'):
        put(directory / f'{name}.{stream}', getattr(result, stream))
    text = result.stderr.decode('utf-8', errors='replace')
    measured = re.search(r'Ran (\d+) tests? in ([0-9.]+)s', text)
    skipped = re.search(r'OK \(skipped=(\d+)\)', text)
    valid = result.returncode == 0 and measured and any(
        re.fullmatch(r'OK(?: \(skipped=\d+\))?', line) for line in text.splitlines())
    row = {'command': command, 'exit_code': result.returncode, 'status': 'passed' if valid else 'failed',
           'run': int(measured[1]) if measured else None, 'seconds': float(measured[2]) if measured else None,
           'skipped': int(skipped[1]) if skipped else 0, 'evidence_kind': 'captured_child_process_result',
           'stdout': binding(f'research/advanced-program/validation/{label}/{name}.stdout'),
           'stderr': binding(f'research/advanced-program/validation/{label}/{name}.stderr')}
    row['passed'] = row['run'] - row['skipped'] if valid else None
    put(directory / f'{name}.json', encoded(row))
    if not valid:
        raise Blocked('current_validation_failed ' + label + '/' + name)
    print(json.dumps({name: {key: value for key, value in row.items() if key not in ('command', 'stdout', 'stderr')}}), flush=True)
    return row


def record(label):
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,39}', label):
        raise Blocked('current_validation_label')
    path = BASE / (label + '.json')
    before = inputs()
    if path.exists():
        old = json.loads(path.read_bytes())
        if old['source_files_after_validation'] != before:
            raise Blocked('validation_inputs_changed_use_new_identity')
        for section in ('host_discovery', 'explicit_wsl'):
            for key in ('stdout', 'stderr'):
                if binding(old[section][key]['path']) != old[section][key]:
                    raise Blocked('validation_original_stream_changed')
        return old
    for key, pin in KEYS.items():
        if before[key] != pin:
            raise Blocked('original_grading_key_changed')
    for name in REVIEWS:
        reviewed(name)
    host = run(label, 'host', ['-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_*.py'])
    wsl = run(label, 'wsl', ['tests/test_vault.py', '--wsl'])
    after = inputs()
    if before != after:
        raise Blocked('sources_changed_during_validation')
    index, records, _ = defensive_knowledge.load(ROOT)
    supplement_index, supplements = curated_history.load(ROOT)
    combined = curated_history.search(ROOT, 'reserve accounting withdrawal')
    from advanced_register_evidence import load as register_evidence
    register = register_evidence()
    from advanced_evaluation_audit import audit
    portfolio = audit()
    from advanced_token_review import regrade as token_regrade
    _, token_grade = token_regrade()
    baseline = json.loads((ROOT / 'research/advanced-program/validation/continuation-v2.json').read_bytes())
    for source, pin in baseline['historical_engine_bytes_unchanged'].items():
        if after[source] != pin:
            raise Blocked('historical_engine_bytes_changed')
    value = {'schema': 1, 'host_discovery': host, 'explicit_wsl': wsl,
             'source_files_after_validation': after, 'original_grading_keys_unchanged': KEYS,
             'historical_engine_bytes_unchanged': baseline['historical_engine_bytes_unchanged'],
             'completed_review_receipts_checked': list(REVIEWS),
              'trusted_retrieval': {'review': index['review']['id'], 'records': len(records),
                 'default_eligible': sum(row['attribution'] not in ('unresolved', 'secondary_reported') for row in records),
                  'secondary_opt_in': sum(row['attribution'] != 'unresolved' for row in records)},
              'optional_retrieval': {'review': supplement_index['review']['id'], 'source_records': len(supplements),
                  'combined_records': combined['record_count'], 'default_eligible': combined['eligible_count']},
              'typed_register': {'publication': binding('research/advanced-program/requirement-register-evidence-v4.json'),
                  'stage5_local_obligations': sum(row['stage'] == 5 for row in register['records']),
                  'wider_taxonomy_promotions': sum(row['kind'] == 'wider_defensive_requirement' and row['stage'] >= 3 for row in register['records'])},
              'source_evaluation': portfolio,
              'token_candidate': {key: token_grade[key] for key in
                  ('status', 'transactions', 'accepted', 'rejected', 'snapshots', 'comparisons', 'token_compatibility_qualified')},
              'current_criterion_overlay': binding('research/advanced-program/gate-adjudication/current-v4.json'),
             'acceptances': [binding('research/advanced-program/' + name) for name in
                             ('stableswap/acceptance.json', 'bridge/direct-books/acceptance.json')],
             'historical_supplement': binding('research/advanced-program/history/early-sources/locally-adjudicated-supplement.json'),
             'workspace_source_control': 'No Git repository; all work local and unpublished.',
             'limits': ['Actual child-process streams captured for both full host and explicit WSL commands.',
                        'Regression totals do not establish security coverage or implementation correctness outside declared profiles.',
                         'Optional supplemental retrieval is separately reviewed; the original42-record retrieval and historical89/97 remain unchanged.',
                         'No token compatibility, Anchor admission, binary-source equivalence or production assurance is inferred.']}
    put(path, encoded(value))
    return value


if __name__ == '__main__':
    value = record(sys.argv[1])
    print(json.dumps({key: value[key] for key in ('host_discovery', 'explicit_wsl', 'trusted_retrieval')}))
