"""Record reviewed candidate decisions while keeping original evidence and keys immutable."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import omni_benchmark

BASE = ROOT / 'research/omni-resumed'


def pin(path):
    return {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}


def review(name, requirement):
    document, receipt = omni_benchmark.response(name)
    if document['acceptance'] != 'accept_bounded' or document['decisions'][requirement]['acceptance'] != 'accept_bounded':
        raise Blocked('candidate_review_not_accepted ' + name)
    return {'id': name, 'receipt': pin(f'research/omni-resumed/receipts/{name}.json'),
        'response': pin(f'research/omni-resumed/responses/{name}.txt'),
        'packet': pin(f'research/omni-resumed/packets/{name}.json')}


def runtime(cycle, name, counts, reference=None):
    if cycle == 1:
        workflow = json.loads((ROOT / 'research/product-cycle1/inputs.json').read_bytes())['workflows'][name]
        saved = json.loads((ROOT / f'research/product-cycle1/acceptance/{name}.json').read_bytes())
    elif cycle == 3:
        prepared = json.loads((ROOT / f'research/product-cycle3/preparation/{name}.json').read_bytes())
        workflow = prepared['workflow']
        saved = json.loads((ROOT / f'research/product-cycle3/acceptance/{name}.json').read_bytes())
    else:
        workflow = json.loads((BASE / 'sustained/preparation.json').read_bytes())['workflow']
        saved = json.loads((BASE / 'sustained/result.json').read_bytes())
    if saved['analysis']['status_counts'] != counts:
        raise Blocked('candidate_saved_counts_differ ' + name)
    alias, = saved['packages']
    package = saved['packages'][alias]
    return {'name': name, 'workflow': workflow, 'alias': alias, 'job': package['job'],
        'evidence_sha256': package['evidence_sha256'], 'expected_counts': counts, 'reference': reference}


def create():
    callback = 'callback-redemption-atomicity'; basket = 'stable-basket-recovery'; sustained = 'withdrawal-backpressure'
    original = [runtime(1, 'accepted', {'satisfied': 76}, {'id': 'settlement', 'args': []}),
        runtime(1, 'broken', {'satisfied': 65, 'violated': 11}), runtime(1, 'compile-failure', {'incomplete': 76})]
    basket_runs = [runtime(3, name, {'satisfied': 93, 'not_applicable': 1}, {'id': 'basket', 'args': [scenario]})
        for name, scenario in [('cycle3-basket', 'dust-recovery'), ('cycle3-basket-derived', 'dust-recovery'),
                               ('cycle3-basket-surplus', 'surplus-recovery')]]
    basket_runs += [runtime(3, 'cycle3-basket-loss', {'satisfied': 87, 'violated': 6, 'not_applicable': 1}),
                    runtime(3, 'cycle3-basket-burn', {'satisfied': 62, 'violated': 31, 'not_applicable': 1}),
                    runtime(3, 'cycle3-basket-compile', {'incomplete': 94})]
    index = {'schema': 1, 'adjudicator': 'local_lead', 'decision': 'accept_original_bounded_gates_with_external_source_and_specification_review',
        'references': {'settlement': pin('tests/labels/settlement_workflow_reference.py'),
                       'basket': pin('tests/labels/cycle3_basket_reference.py'),
                       'sustained': pin('tests/labels/settlement_sustained_reference.py')},
        'closures': {
            callback: {'review': review('callback-closure-review', callback), 'runtime': original,
                'limitations': 'Original three-actor, 130 internal-unit lifecycle with owner refund, callback rollback and retry. No external token, arbitrary callback or deployed dependency guarantee.'},
            basket: {'review': review('basket-closure-review', basket), 'runtime': basket_runs,
                'limitations': 'Two supplied ordinary assets at fixed A:B quote prices 2:1, B-first FIFO partial redemption and supplied recovery. Two ledger implementations share the same policy; no general price, token, per-recipient attribution or gas-bound claim.'},
            sustained: {'review': review('sustained-runtime-review', sustained),
                'runtime': [*original, runtime(4, 'settlement-sustained', {'satisfied': 64}, {'id': 'sustained', 'args': []})],
                'limitations': 'Original source plus a supplemental four-actor/two-outage trace and an 18-entry queue. At most 16 initial queue entries examined per call; fairness assumes supplied readiness, continued calls, adequate gas and returning callbacks. Retry storage and callback gas remain unbounded.'}},
        'adjudication': {
            'recorder_defect_claims': 'Rejected and explicitly withdrawn in callback follow-up. Raw recording, independent typed expectations and reference calculations remain separate.',
            'callback_control': 'The original broken implementation is rejected with eleven original violations; compile failure is incomplete, not a runtime defect verdict.',
            'basket_controls': 'Loss clearing and full-claim consumption remain rejected with six and thirty-one violated assertions; these are two source defects, not thirty-seven distinct findings.',
            'method_inventory': 'Listed Forge/Fraction/TLC methods are available or candidate methods, not a requirement to run every method. Runtime plus reviewed independent arithmetic satisfies the original financial gate. No new TLC/source-equivalence claim.',
            'sustained_residuals': 'Per-step queue contents partly derive from reviewed source. Full gas-adversary behavior, complete authorization matrices and general storage bounds are unestablished and receive no coverage credit.',
            'originals': 'Original fixtures, grading keys, billing receipts and candidate records remain unchanged; this index adds the current disposition.'},
        'new_obligation_count': 3, 'previous_coverage': [85, 97], 'resulting_coverage': [88, 97],
        'ai_authority': 'Source/specification advisory review only; runtime and arithmetic are rechecked independently by the coverage consumer.'}
    put(BASE / 'candidate-decisions.json', encoded(index))
    return {'path': 'research/omni-resumed/candidate-decisions.json', 'sha256': sha256(encoded(index)).hexdigest(),
            'accepted_obligations': list(index['closures'])}


if __name__ == '__main__':
    print(json.dumps(create()))
