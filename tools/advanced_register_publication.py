"""Publish the corrected register under a new identity and retain rejected source/publication bytes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import requirement_register


def bind(path):
    return {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}


def publish():
    coverage = json.loads((ROOT / 'research/advanced-program/current-coverage.json').read_bytes())
    value = requirement_register.build(ROOT, coverage)
    wider = [row for row in value['records'] if row['kind'] == 'wider_defensive_requirement']
    if (len(wider) != 338 or len(value['records']) != 435 or value['original_local_obligations'] != 97
            or any('**Sovryn' in row['failure_condition'] or '**Moola' in row['failure_condition'] for row in wider)):
        raise Blocked('corrected_register_inventory_unexpected')
    put(ROOT / requirement_register.PUBLICATION_PATH, encoded(value))
    record = {'schema': 2, 'status': 'corrected_publication_pending_independent_review',
        'publication': bind(requirement_register.PUBLICATION_PATH),
        'inputs': [bind(path) for path in ('src/requirement_register.py', 'defi-security-taxonomy.md',
            'research/advanced-program/current-coverage.json', 'src/engine_results.py')],
        'preserved_rejected_publication': bind('research/advanced-program/requirement-register.json'),
        'preserved_rejected_source': bind('research/advanced-program/engine-proposals/requirement_register-v1-rejected.py'),
        'completed_rejection': bind('research/omni-resumed/receipts/adv-register-capability-review.json'),
        'records': len(value['records']), 'wider_conditions': len(wider), 'local_obligations': 97,
        'stage_counts': value['stage_counts'],
        'historical_local_claims': dict(Counter(str(row['historical_claimed_stage']) for row in value['records']
                                               if row['kind'] == 'historical_local_obligation')),
        'validated_promotions': sum(row['stage'] >= 3 for row in value['records']),
        'scope': 'Corrected indexing and evidence-promotion contracts. Existing 89/97 receipts remain authoritative '
                 'for their original bounded scope; summary objects alone do not requalify typed stage 3/4/5 claims.'}
    put(ROOT / 'research/advanced-program/register-correction-v2.json', encoded(record))
    return record


if __name__ == '__main__':
    print(json.dumps(publish()))
