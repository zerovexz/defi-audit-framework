"""Assess original candidate acceptance and finite queue assumptions without replacing fixtures."""
from collections import deque
from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from package_preparation import encoded
from product_acceptance import put
import workflow_evidence


def step(queue, pending, blocked, batch, *, rotate=True):
    scanned = min(batch, len(queue))
    paid = []
    for _ in range(scanned):
        identity = queue.popleft()
        if not pending[identity]:
            continue
        if identity in blocked:
            queue.append(identity) if rotate else queue.appendleft(identity)
            if not rotate:
                break
        else:
            pending[identity] = False
            paid.append(identity)
    return paid


def finite_assumptions():
    states = 0
    maximum_calls = 0
    for actors in (2, 3, 4):
        for order in permutations(range(actors)):
            for pending_bits in product((False, True), repeat=actors):
                for blocked_bits in product((False, True), repeat=actors):
                    blocked = {i for i, value in enumerate(blocked_bits) if value}
                    for batch in (1, 2, 3):
                        queue, pending = deque(order), list(pending_bits)
                        available = {i for i, value in enumerate(pending) if value and i not in blocked}
                        bound = (actors + batch - 1) // batch
                        paid = set()
                        for _ in range(bound):
                            paid.update(step(queue, pending, blocked, batch))
                        if not available <= paid:
                            raise ValueError('bounded_peer_progress_failed')
                        # Explicit supplied recovery: all remaining receivers accept from this point.
                        recovery_bound = (len(queue) + batch - 1) // batch
                        for _ in range(recovery_bound):
                            step(queue, pending, set(), batch)
                        if any(pending):
                            raise ValueError('conditional_recovery_failed')
                        states += 1
                        maximum_calls = max(maximum_calls, bound + recovery_bound)
    queue, pending = deque([0, 1]), [True, True]
    for _ in range(3):
        step(queue, pending, {0}, 1, rotate=False)
    if pending != [True, True]:
        raise ValueError('opposed_fairness_control_not_detected')
    return {'method': 'existing_exact_finite_state_enumeration', 'initial_states_and_batch_settings': states,
            'actors': [2, 3, 4], 'batch_sizes': [1, 2, 3], 'max_combined_scheduled_calls': maximum_calls,
            'peer_progress': 'verified_in_model_with_tail_rotation', 'supplied_recovery': 'verified_in_model',
            'opposed_head_stuck_control': {'actors': 2, 'batch': 1, 'blocked': [0], 'calls': 3, 'both_still_pending': True},
            'assumptions': ['Finite initial queue and no newly inserted actors during the bound.',
                'Settlement calls continue with the selected batch bound and each callback returns.',
                'Dependency readiness and all receiver recovery are explicit external conditions.'],
            'source_equivalence': 'not_proven', 'runtime_measurements': False}


def review():
    prior = json.loads((ROOT / 'research/product-cycle2/candidate-review.json').read_bytes())
    variants = {}
    for name, row in prior['variants'].items():
        report = json.loads((ROOT / f"runs/exports/{row['job']}.json").read_bytes())
        # Validate the original raw recorder and report; the original reference and expected values are unchanged.
        workflow = json.loads((ROOT / row['workflow']['path']).read_bytes())
        assertions = json.loads((ROOT / workflow['assertions']['path']).read_bytes())
        workflow_evidence.checked(report, assertions['packages']['book'], expected_digest=row['evidence_sha256'], root=ROOT)
        source = report['scope']['source']
        for filename, digest in row['sources'].items():
            if sha256((ROOT / source / filename).read_bytes()).hexdigest() != digest:
                raise ValueError('original_candidate_source_changed')
        variants[name] = {'original_job': row['job'], 'evidence_sha256': row['evidence_sha256'],
                          'counts': row['counts'], 'original_source_pins_verified': True}
    reference = prior['original_reference']
    if sha256((ROOT / reference['path']).read_bytes()).hexdigest() != reference['sha256']:
        raise ValueError('original_specification_reference_changed')
    finite = finite_assumptions()
    result = {'schema': 1, 'reviewer': 'local_lead', 'independent_external_review': 'blocked_not_performed',
        'original_reference': reference, 'variants': variants, 'finite_queue_model': finite,
        'acceptance_criteria': [
            {'obligation': 'callback-redemption-atomicity', 'criterion': 'Accepted/rejected paths and reconciled ledgers after refund/redemption.',
             'runtime_evidence': 'bounded_pass', 'details': 'Original 64 quantities and 76 checks preserve both 130-unit conservation and the 35-unit post-refund liability. The defective source loses 20 units.',
             'catalog_decision': 'not_accepted_for_promotion', 'missing': ['Independent source and financial-specification review required by the product acceptance decision.']},
            {'obligation': 'withdrawal-backpressure', 'criterion': 'Bounded fairness, accepted/final/rejected states and recovered liabilities with at least two queued actors.',
             'runtime_evidence': 'finite_three_actor_candidate_only', 'details': 'Original source limits scanned entries to sixteen and rotates failures. Only one dependency-unavailable interval, two calls within it and one receiver-refusal attempt are measured.',
             'catalog_decision': 'not_accepted_for_promotion', 'missing': ['Independent source/specification review.',
                 'A finite model does not add unmeasured runtime episodes or establish source equivalence.']}],
        'source_findings': [{'file': 'assessments/settlement-workflow/contracts/SettlementBook.sol', 'line': 43,
                'finding': 'The per-call bound counts scanned entries, not guaranteed payments. Failed deliveries append a new queue entry; persistent retries grow storage even when the active pending count is fixed.'},
            {'file': 'assessments/settlement-workflow/checks/Observe.t.sol', 'line': 44,
                'finding': 'Two settle calls while ready is false are two observations in one outage interval. They are not two independently injected dependency outages.'},
            {'file': 'assessments/settlement-workflow/contracts/SettlementBook.sol', 'line': 65,
                'finding': 'The callback has no explicit gas budget, so finite scan count alone does not guarantee peer progress against an arbitrary non-returning or gas-consuming receiver.'}],
        'defective_source_decision': 'rejected_with_original_eleven_violations', 'new_catalog_obligations': [],
        'replacement_fixtures_created': False, 'original_jobs_reexecuted': False, 'provider_requests': 0}
    put(ROOT / 'research/product-cycle3/candidate-acceptance.json', encoded(result))
    # Existing prepared financial source packet remains the first assignment. Supplement it with original evidence/specification.
    packet = {'schema': 1, 'status': 'prepared_not_dispatched', 'model': 'gpt-6.1-sol',
        'existing_source_assignment': 'research/product-cycle1/assignments/financial-reference-review.json',
        'independent_second_review_inputs': {'source': prior['variants']['accepted']['sources'],
                                            'original_reference': reference,
                                            'original_evidence': {name: row for name, row in variants.items()}},
        'review_questions': ['Derive the original ledger transitions before comparing the separate reference.',
            'Check the unmodified candidate against each existing acceptance criterion.',
            'Distinguish two calls in an outage from two outage episodes, and finite model evidence from source/runtime evidence.',
            'Report source/specification errors, limitations and disagreements with cited original lines/rows.'],
        'blocked_by': 'Historical Omni accounting, combined limits/prices and cycle spending decision unresolved.',
        'provider_requests': 0}
    put(ROOT / 'research/product-cycle3/reviews/original-candidate-supplement.json', encoded(packet))
    return result


if __name__ == '__main__':
    result = review()
    print(json.dumps({'candidate_decisions': result['acceptance_criteria'], 'finite_queue_model': result['finite_queue_model']}))
