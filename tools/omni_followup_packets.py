"""Supply complete pinned closures and actual new evidence to fresh external reviewers."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import defensive_catalog
import omni_opencode_delegate

BASE = ROOT / 'research/omni-resumed'


def files(paths):
    result = {}
    for name in paths:
        raw = (ROOT / name).read_bytes()
        result[name] = {'sha256': sha256(raw).hexdigest(),
                       'text': '\n'.join(f'{index}: {line}' for index, line in enumerate(raw.decode('utf-8').splitlines(), 1))}
    return result


def save(name, provider, task, paths, evidence, requirements=()):
    criteria = [row for row in defensive_catalog.gaps(ROOT)['gaps'] if row['id'] in requirements]
    value = {'schema': 1, 'id': name, 'provider': provider, 'task': task, 'files': files(paths),
        'evidence': evidence, 'original_criteria': criteria,
        'rules': ['Independent review, no tools or execution. Derive arithmetic separately before comparing.',
            'Preserve original acceptance criteria. State accept_bounded, reject or incomplete for each requirement.',
            'The Solidity recorder intentionally emits raw values. Generic typed workflow assertions and a separate financial reference grade them; Forge Success alone is not a product verdict.',
            'Never embed the expected answers into the recorder or replace original frozen fixtures.',
            'Keep runtime, mathematical/model and AI/source review evidence separate. No production or universal liveness claim.',
            'Quote exact supplied file/line/check evidence. Distinguish a demonstrated defect from an untested condition.',
            'Return JSON only, at most 2500 words.'],
        'output_schema': {'acceptance': 'accept_bounded|reject|incomplete', 'decisions': {},
            'findings': [{'file': 'path', 'line': 1, 'claim': 'text', 'evidence': 'text'}],
            'derived_values': {}, 'missing_evidence': [], 'replacements': [], 'tests': []}}
    raw = encoded(value)
    if len(raw) > 512 << 10:
        raise Blocked('followup_packet_too_large')
    put(BASE / 'packets' / (name + '.json'), raw)
    return name


def prepare():
    names = []
    telemetry = omni_opencode_delegate.session_telemetry(Path(json.loads((BASE / 'receipts/callback-review.json').read_bytes())['isolated_session_database']))
    put(BASE / 'telemetry/callback-review.json', encoded(telemetry))
    original = 'assessments/settlement-workflow'
    paths = [f'{original}/contracts/SettlementBook.sol', f'{original}/checks/Observe.t.sol',
        'assessments/settlement-broken/contracts/SettlementBook.sol', 'tests/labels/settlement_workflow_reference.py',
        'specifications/assurance/product-settlement-accepted.json',
        'research/product-cycle3/candidate-acceptance.json']
    names.append(save('callback-closure-review', 'omni2',
        'Review complete original callback source, original broken-source control, immutable acceptance and generic assertion architecture. Confirm or correct the prior review, which treated the intentionally raw recorder as a harness defect because it lacked the separate assertion plan. Decide the original callback-redemption-atomicity gate only.',
        paths, {'prior_review': json.loads((BASE / 'responses/callback-review.txt').read_text()),
                'accepted_workflow': json.loads((ROOT / 'research/product-cycle1/acceptance/accepted.json').read_bytes())['analysis'],
                'broken_workflow': json.loads((ROOT / 'research/product-cycle1/acceptance/broken.json').read_bytes())['analysis']},
        ['callback-redemption-atomicity']))
    basket_paths = ['tests/labels/cycle3_basket_reference.py']
    evidence = {}
    for name in ('cycle3-basket', 'cycle3-basket-derived', 'cycle3-basket-surplus'):
        basket_paths += [f'assessments/{name}/contracts/Asset.sol', f'assessments/{name}/contracts/Basket.sol',
                         f'assessments/{name}/checks/Observe.t.sol', f'assessments/{name}/assessment.json']
        value = json.loads((ROOT / f'research/product-cycle3/acceptance/{name}.json').read_bytes())
        job = value['packages']['basket']['job']
        report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
        evidence[name] = {'job': job, 'evidence_sha256': report['evidence_hash'],
                         'values': {key: row['value'] for key, row in value['packages']['basket']['measurements'].items()},
                         'status_counts': value['analysis']['status_counts'],
                         'raw_forge': next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package')}
    names.append(save('basket-closure-review', 'omni2',
        'Review the complete source/dependency/recorder closures for both original candidate basket implementations and the surplus scenario against the original stable-basket-recovery gate. Close missing-source issues from the earlier packet only if these supplied exact closures establish them. Do not infer arbitrary asset or price compatibility.',
        basket_paths, evidence, ['stable-basket-recovery']))
    paths = ['src/package_compatibility.py', 'tools/package_worker.py', 'src/package_gate.py',
             'tests/test_omni_resumed.py', 'research/omni-resumed/compatibility/compiler-before.json',
             'research/omni-resumed/compatibility/compiler-after.json']
    names.append(save('compatibility-patch-review', 'openai',
        'Independently review the implemented direct-import resolution correction and actual pinned compiler differential. Identify regressions or missing boundary controls. Accept or reject the exact current patch; propose a focused test only for a substantive unresolved behavior.', paths, {}))
    paths = ['assessments/settlement-workflow/contracts/SettlementBook.sol',
        'assessments/settlement-sustained/contracts/SettlementBook.sol', 'assessments/settlement-sustained/checks/Observe.t.sol',
        'tests/labels/settlement_sustained_reference.py', 'research/omni-resumed/sustained/commitment.json']
    result = json.loads((BASE / 'sustained/result.json').read_bytes())
    evidence = {'original_review': json.loads((BASE / 'responses/backpressure-review.txt').read_text()),
        'supplemental_measurements': {key: row['value'] for key, row in result['packages']['book']['measurements'].items()},
        'counts': result['analysis']['status_counts'], 'source_unchanged': True}
    names.append(save('sustained-runtime-review', 'omni2',
        'Review the new supplemental runtime recorder/reference on the unchanged original implementation, alongside the original backpressure review. Check two distinct readiness outages, persistent failures, two progressing original peers, later arrival, cancellation, 0/1/16/17 batch boundaries and the 18-entry queue. Decide whether the original withdrawal-backpressure gate is satisfied within its existing stated conditions; retain every missing condition. No fixture replacement or universal gas/storage claim.',
        paths, evidence, ['withdrawal-backpressure']))
    return {'prepared': names}


if __name__ == '__main__':
    print(json.dumps(prepare()))
