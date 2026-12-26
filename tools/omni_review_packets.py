"""Build bounded source/specification review packets; no evaluator grading key supplied."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from package_preparation import encoded
from product_acceptance import put


def prepare():
    sources = {
        'callback-review': ('openai', ['assessments/settlement-workflow/contracts/SettlementBook.sol',
            'assessments/settlement-workflow/checks/Observe.t.sol', 'tests/labels/settlement_workflow_reference.py']),
        'backpressure-review': ('omni2', ['assessments/settlement-workflow/contracts/SettlementBook.sol',
            'assessments/settlement-workflow/checks/Observe.t.sol', 'tests/labels/settlement_workflow_reference.py']),
        'basket-review': ('openai', ['assessments/cycle3-basket/contracts/Asset.sol', 'assessments/cycle3-basket/contracts/Basket.sol',
            'assessments/cycle3-basket/checks/Observe.t.sol', 'assessments/cycle3-basket-derived/contracts/Basket.sol',
            'tests/labels/cycle3_basket_reference.py']),
        'compatibility-engineering': ('omni2', ['src/package_compatibility.py', 'src/package_preparation.py',
            'src/workflow_plan.py', 'src/specification_authoring.py', 'tests/test_product_cycle3.py'])}
    for name, (provider, paths) in sources.items():
        rules = ['Independent review only. No tools, provider calls or execution; no self-approval.',
                 'Derive expected behavior first, then compare source, reference and measurements.',
                 'Keep source defects, incomplete measurements, specification defects and unsupported claims separate.',
                 'Quote supplied file/line or measurement evidence. Return JSON only, at most 2500 words.']
        task = ('Review the original callback-redemption-atomicity acceptance criterion: accepted/rejected paths, refund/redemption, both ledgers reconciled.'
                if name == 'callback-review' else
                'Review withdrawal-backpressure against bounded fairness, accepted/final/rejected states and recovered liabilities for two or more actors. State exact missing runtime evidence and assumptions.'
                if name == 'backpressure-review' else
                'Review stable-basket-recovery: two asset balance changes, circulating liability and residual loss through partial recovery. Review both ledger implementations and independent arithmetic expectations.'
                if name == 'basket-review' else
                'Identify and propose a concrete minimal full-function patch for the most important demonstrated preparation/compiler/dependency mismatch. Preserve admission/isolation and historical schemas. Return replacements with old/new text and focused tests. Do not merely propose a roadmap.')
        files = {path: {'sha256': sha256((ROOT / path).read_bytes()).hexdigest(),
                        'text': '\n'.join(f'{i}: {line}' for i, line in enumerate((ROOT / path).read_text(encoding='utf-8').splitlines(), 1))}
                 for path in paths}
        measurements = {}
        if name in ('callback-review', 'backpressure-review'):
            prior = json.loads((ROOT / 'research/product-cycle2/candidate-review.json').read_bytes())
            for variant in ('accepted', 'broken'):
                job = prior['variants'][variant]['job']
                report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
                forge = next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package')
                measurements[variant] = {'job': job, 'evidence_sha256': report['evidence_hash'],
                    'original_rows': forge['observations'], 'original_forge_output': forge['stdout']}
        elif name == 'basket-review':
            for variant in ('cycle3-basket', 'cycle3-basket-surplus', 'cycle3-basket-derived'):
                saved = json.loads((ROOT / f'research/product-cycle3/acceptance/{variant}.json').read_bytes())
                measurements[variant] = {label: row['value'] for label, row in saved['packages']['basket']['measurements'].items()}
        packet = {'schema': 1, 'id': name, 'provider': provider, 'task': task, 'rules': rules,
            'output_schema': {'findings': [{'severity': 'high|medium|low', 'file': 'path', 'line': 1, 'claim': 'text', 'evidence': 'text'}],
                'acceptance': 'accept_bounded|reject|incomplete', 'acceptance_reason': 'text', 'derived_values': {},
                'missing_evidence': [], 'replacements': [{'file': 'path', 'old': 'exact text', 'new': 'replacement'}], 'tests': []},
            'files': files, 'measurements': measurements, 'execution_boundary': 'Approved local educational sources only; fixed assumptions; production generalization unestablished.'}
        put(ROOT / 'research/omni-resumed/packets' / (name + '.json'), encoded(packet))
    print(json.dumps({'prepared': list(sources)}))


if __name__ == '__main__':
    prepare()
