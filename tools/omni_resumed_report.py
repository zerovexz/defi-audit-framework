"""Publish reproducible resumed-development evidence without changing historical artifacts."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
import assessment
import assessment_workflow
import defensive_coverage
from foundation import Blocked
from phase2 import Queue
from package_preparation import encoded
from product_acceptance import put
import reviewed_candidates

BASE = ROOT / 'research/omni-resumed'


def providers():
    rows = []
    totals = {'input': 0, 'output': 0, 'reasoning': 0, 'cache_read': 0, 'cache_write': 0}
    for path in sorted((BASE / 'receipts').glob('*.json')):
        receipt = json.loads(path.read_bytes())
        telemetry = receipt.get('session_telemetry')
        if telemetry is None:
            telemetry = json.loads((BASE / 'telemetry' / path.name).read_bytes())
        packet = BASE / 'packets' / path.name
        response = BASE / 'responses' / (path.stem + '.txt')
        if (sha256(packet.read_bytes()).hexdigest() != receipt['packet_sha256']
                or sha256(response.read_bytes()).hexdigest() != receipt['response_sha256']):
            raise Blocked('provider_artifact_changed')
        if telemetry['saved_accounts'] or telemetry['saved_credentials'] or telemetry['tool_content_parts']:
            raise Blocked('provider_isolation_record_disagrees')
        for message in telemetry['messages']:
            if message['model']['providerID'] != receipt['provider'] or message['model']['id'] != receipt['model']:
                raise Blocked('provider_route_record_disagrees')
            tokens = message['tokens']
            for key in ('input', 'output', 'reasoning'):
                totals[key] += tokens.get(key, 0)
            for key in ('read', 'write'):
                totals['cache_' + key] += tokens.get('cache', {}).get(key, 0)
        rows.append({'id': receipt['id'], 'provider': receipt['provider'], 'status': receipt['status'],
            'elapsed_seconds': receipt['elapsed_seconds'], 'response_sha256': receipt['response_sha256'],
            'telemetry': telemetry, 'started_utc': receipt['started_utc'], 'finished_utc': receipt['finished_utc']})
    ordered = sorted(rows, key=lambda row: row['started_utc'])
    nonoverlap = all(left['finished_utc'] <= right['started_utc'] for left, right in zip(ordered, ordered[1:]))
    if not nonoverlap:
        raise Blocked('shared_provider_generation_overlap')
    return {'assignments': len(rows), 'completed': sum(row['status'] == 'completed' for row in rows),
        'by_provider': {provider: sum(row['provider'] == provider for row in rows) for provider in ('openai', 'omni2')},
        'model': 'gpt-6.1-sol', 'session_tokens': totals, 'provider_charge': None,
        'usage_meaning': 'Raw OpenCode session token categories; no assumed charge or inferred total-token semantics.',
        'catalog_estimates_are_billing': False, 'shared_generations_nonoverlapping': nonoverlap,
        'observed_session_retry_parts': sum(row['telemetry']['retry_content_parts'] for row in rows),
        'actual_http_retry_count': None, 'launcher_retries': 0, 'key_fallbacks': 0, 'rows': rows}


def publish():
    started = perf_counter()
    queue = Queue(ROOT / 'runs/queue.sqlite3')
    with closing(queue.db):
        read = lambda job: assessment.report(queue, job)
        candidates = reviewed_candidates.published(ROOT, read)
        coverage = defensive_coverage.coverage(ROOT, read)
        supplemental = json.loads((BASE / 'sustained/identity.json').read_bytes())
        before = queue.db.execute('select count(*) from task').fetchone()[0]
        assessment_workflow.execute(ROOT, queue, supplemental['id'], assessment.execute, assessment.attach_scope)
        resumed = assessment_workflow.report(ROOT, queue, supplemental['id'], read)
        after = queue.db.execute('select count(*) from task').fetchone()[0]
        original = json.loads((BASE / 'sustained/result.json').read_bytes())
        if resumed != original or before != after:
            raise Blocked('sustained_terminal_resume_changed')
    remaining = [row['id'] for row in coverage['requirements'] if row['operational_evidence'] == 'unsupported']
    if coverage['bounded_anchors'] != 88 or coverage['total'] != 97 or len(remaining) != 9:
        raise Blocked('resumed_coverage_count_disagrees')
    result = {'schema': 1, 'candidate_closures': candidates,
        'coverage': {'total': coverage['total'], 'bounded': coverage['bounded_anchors'], 'unsupported': remaining},
        'provider': providers(), 'supplemental_terminal_resume_unchanged': True,
        'new_runtime_jobs': [resumed['packages']['book']['job']],
        'frozen_inputs': {}, 'validation': json.loads((BASE / 'validation/index.json').read_bytes()),
        'limits': ['Coverage is the original bounded local program, not production validation.',
            'AI review is advisory, tool-free and author-independent for lead-authored candidates; same provider/model family does not establish organizational independence.',
            'Five Rust notice texts, redistribution qualification and production cryptographic setup trust remain unresolved.',
            'Custom Solana SBF/CPI/SPL, supplied native source compilation, Move and Cairo need separately qualified profiles.']}
    for cycle in (1, 3):
        folder = ROOT / f'research/product-cycle{cycle}/evaluation'
        commitment = json.loads((folder / 'commitment.json').read_bytes())
        key = ROOT / ('tests/labels/product-workflow-evaluation.json' if cycle == 1 else 'tests/labels/product-cycle3-evaluation.json')
        if (sha256(key.read_bytes()).hexdigest() != commitment['labels_sha256']
                or sha256((folder / 'cases.json').read_bytes()).hexdigest() != commitment['cases_sha256']):
            raise Blocked('frozen_original_key_changed')
        result['frozen_inputs'][str(cycle)] = {'cases_sha256': sha256((folder / 'cases.json').read_bytes()).hexdigest(),
                                              'labels_sha256': sha256(key.read_bytes()).hexdigest()}
    # Wall time is intentionally not stored in the immutable publication: repeated reads reproduce bytes.
    put(BASE / 'coverage.json', encoded(coverage))
    put(BASE / 'results.json', encoded(result))
    return {'coverage': result['coverage'], 'provider_assignments': result['provider']['assignments'],
            'usage': result['provider']['session_tokens'], 'read_seconds': round(perf_counter() - started, 3)}


if __name__ == '__main__':
    print(json.dumps(publish()))
