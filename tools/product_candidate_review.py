"""Recheck original candidate measurements; record lead review without claiming peer approval."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import package_preparation
from product_acceptance import put
import verification
import workflow_evidence
import workflow_plan


def review():
    path = 'tests/labels/settlement_workflow_reference.py'
    raw = (ROOT / path).read_bytes()
    if sha256(raw).hexdigest() != '26380277dc09342000aaa33865d77bde94cdadca309d17c996ba448d08f12728':
        raise ValueError('original_reference_changed')
    reference = ModuleType('original_settlement_reference')
    exec(compile(raw, path, 'exec'), reference.__dict__)
    expected = dict(reference.expected())
    inputs = json.loads((ROOT / 'research/product-cycle1/inputs.json').read_bytes())['workflows']
    variants = {}
    for name in ('accepted', 'broken', 'compile-failure'):
        binding = inputs[name]
        plan = workflow_plan.read(ROOT, binding['path'], binding['sha256'])
        saved = json.loads((ROOT / f'research/product-cycle1/acceptance/{name}-final.json').read_bytes())
        job = saved['packages']['book']['job']
        report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
        checked = workflow_evidence.checked(report, plan['assertions']['packages']['book'], plan['packages']['book']['scope'], root=ROOT)
        result = verification.evaluate(plan['assertions'], {'book': job}, lambda _: checked)
        if result['status_counts'] != saved['analysis']['status_counts']:
            raise ValueError('original_comparison_changed')
        state, readings, reason = verification.values(checked, plan['assertions']['packages']['book'])
        if name == 'accepted' and any(readings[key]['value'] != value for key, value in expected.items()):
            raise ValueError('reference_disagrees_with_original_measurements')
        variants[name] = {'workflow': binding, 'workflow_id': saved['id'], 'job': job,
            'evidence_sha256': report['evidence_hash'], 'counts': result['status_counts'],
            'original_rows': len(readings), 'measurement_status': state, 'measurement_reason': reason,
            'violations': [{'id': row['id'], 'observed': row.get('left'), 'expected': row.get('right'), 'unit': row.get('unit')}
                           for row in result['checks'] if row['status'] == 'violated'],
            'sources': report['scope']['approved_inputs']}
    snapshots = {stage: {field: expected[stage + '-' + field] for field in reference.FIELDS}
                 for stage in ('reserved', 'refunded', 'outage', 'partial', 'recovered', 'closed')}
    result = {'schema': 1, 'reviewer': 'local_lead', 'independent_external_review': 'blocked_not_performed',
        'original_reference': {'path': path, 'sha256': sha256(raw).hexdigest()}, 'variants': variants,
        'snapshots': snapshots, 'catalog_obligations_promoted': [],
        'findings': [
            {'id': 'callback-rollback', 'file': 'assessments/settlement-workflow/contracts/SettlementBook.sol', 'line': 57,
             'finding': 'Self-only delivery consumes liability and cash before callback. Requiring callback success reverts that entire delivery subcall on refusal; the outer batch retains and requeues the pending claim.',
             'measurement': 'Original partial snapshot keeps A pending and at zero received while B receives 15. The source mutation loses 20 units; original conservation becomes 110 against 130.'},
            {'id': 'refund-reclassification', 'file': 'assessments/settlement-workflow/contracts/SettlementBook.sol', 'line': 36,
             'finding': 'Cancellation returns 10 pending units to C credit once, leaves cash unchanged and reduces liability from 45 to 35.',
             'measurement': 'Original refunded snapshot: cash 130, liability 35, credits 40/25/30; repeated cancellation is rejected.'},
            {'id': 'conditional-progress', 'file': 'assessments/settlement-workflow/contracts/SettlementBook.sol', 'line': 43,
             'finding': 'The bound is 16 scanned entries per call, including cancelled or failed entries. The starting available count prevents processing a requeued claim twice in the same batch.',
             'measurement': 'Two not-ready calls leave head at zero; one ready call pays B while A fails, then one recovered call pays A while skipping cancelled C.'},
            {'id': 'liveness-assumptions', 'file': 'assessments/settlement-workflow/contracts/SettlementBook.sol', 'line': 65,
             'finding': 'Completion requires readiness, a receiver that eventually accepts, funded internal units, continuing settlement calls and enough gas. Callback gas has no separately imposed stipend. No universal throughput, permanent-failure completion or source-equivalent temporal proof follows.',
             'measurement': 'Only the original finite three-actor lifecycle and explicit recovery are measured.'}],
        'acceptance': {'callback-redemption-atomicity': 'candidate_bounded_measurements_consistent; independent_source_and_specification_review_pending',
                       'withdrawal-backpressure': 'candidate_finite_progress_consistent; independent_review_and_broader_conditional_fairness_acceptance_pending'},
        'network': False, 'provider_calls': 0, 'reexecuted_original_jobs': False}
    put(ROOT / 'research/product-cycle2/candidate-review.json', package_preparation.encoded(result))
    return result


if __name__ == '__main__':
    result = review()
    print(json.dumps({'variants': {name: row['counts'] for name, row in result['variants'].items()},
                      'independent_external_review': result['independent_external_review'], 'promotions': []}))
