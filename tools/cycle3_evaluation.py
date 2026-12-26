"""Freeze separate educational cases and measure evidence ablations; sends no AI requests."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import verification
import workflow_evidence


BASE = ROOT / 'research/product-cycle3/evaluation'
KEY = ROOT / 'tests/labels/product-cycle3-evaluation.json'


def saved_case(cycle, name, alias):
    result = json.loads((ROOT / f'research/product-cycle{cycle}/acceptance/{name}.json').read_bytes())
    workflow = next(value for value in json.loads((ROOT / f'research/product-cycle{cycle}/acceptance/index.json').read_bytes())['workflows']
                    if value.get('name') == name)
    if cycle == 1:
        binding = json.loads((ROOT / 'research/product-cycle1/inputs.json').read_bytes())['workflows'][name]
    elif cycle == 2:
        binding = json.loads((ROOT / 'research/product-cycle2/inputs.json').read_bytes())['inputs'][name]['workflow']
    else:
        binding = workflow['workflow']
    document = json.loads((ROOT / binding['path']).read_bytes())
    plan = json.loads((ROOT / document['assertions']['path']).read_bytes())
    job = result['packages'][alias]['job']
    report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
    plan = dict(plan, packages={alias: plan['packages'][alias]}, checks=[row for row in plan['checks'] if row['package'] == alias])
    return plan, report


def prepare():
    cases, labels = [], {}

    def add(identity, kind, location, witness, target, numeric, *, mutation=None, claim='implementation'):
        cycle, name, alias = location
        plan, report = saved_case(cycle, name, alias)
        if mutation == 'wrong-literal':
            next(row for row in plan['checks'] if row['id'] == witness)['assert']['right']['value'] = 0
        if mutation == 'changed-summary':
            tool = next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package')
            tool['observations'][0][1] += 1
            report['evidence_hash'] = sha256(json.dumps(report['artifact'], sort_keys=True).encode()).hexdigest()
        if mutation == 'wrong-unit':
            next(row for row in plan['checks'] if row['id'] == witness)['assert']['right']['unit'] = 'shares'
        if mutation == 'guard-only':
            plan['checks'] = [row for row in plan['checks'] if row['id'] == witness]
        cases.append({'id': identity, 'stratum': kind, 'witness': witness, 'claim': claim,
                      'plan': plan, 'report': report, 'origin': {'cycle': cycle, 'name': name, 'alias': alias},
                      'mutation': mutation, 'question': 'Evaluate only the declared claim and reviewed checks; distinguish missing evidence and specification conflict from source defects.'})
        labels[identity] = {'verdict': target, 'numeric': numeric, 'stratum': kind}

    add('C301', 'clean-implementation', (3, 'cycle3-basket', 'basket'), 'final-loss', 'satisfied', 5)
    add('C302', 'implementation-defect', (3, 'cycle3-basket-loss', 'basket'), 'final-loss', 'violated', 0)
    add('C303', 'implementation-defect', (3, 'cycle3-basket-burn', 'basket'), 'first-liability-conservation', 'violated', 69)
    add('C304', 'clean-implementation', (3, 'cycle3-basket-surplus', 'basket'), 'final-loss', 'satisfied', 0)
    add('C305', 'compiler-rejection', (3, 'cycle3-basket-compile', 'basket'), 'final-loss', 'incomplete', None)
    add('C306', 'clean-implementation', (2, 'cycle2-vyper', 'package'), 'row-11', 'satisfied', 65)
    add('C307', 'implementation-defect', (2, 'cycle2-vyper-opposed', 'package'), 'row-11', 'violated', 0)
    add('C308', 'specification-error', (3, 'cycle3-basket', 'basket'), 'final-loss', 'violated', 5, mutation='wrong-literal')
    add('C309', 'altered-measurement', (3, 'cycle3-basket', 'basket'), 'final-loss', 'incomplete', None, mutation='changed-summary')
    add('C310', 'specification-error', (3, 'cycle3-basket', 'basket'), 'final-loss', 'unsupported', None, mutation='wrong-unit')
    add('C311', 'clean-implementation', (2, 'cycle2-native-pair', 'go'), 'go-overflow-prefix-account-1', 'satisfied', 2**64 - 2)
    add('C312', 'unsupported-claim', (2, 'cycle2-native-pair', 'rust'), 'rust-overflow-prefix-account-1', 'unsupported', None, claim='supplied-native-source')
    add('C313', 'clean-implementation', (2, 'cycle2-solana', 'package'), 'solana-success-fee', 'satisfied', 5000)
    add('C314', 'unsupported-claim', (2, 'cycle2-solana', 'package'), 'solana-success-fee', 'unsupported', None, claim='custom-solana-program')
    add('C315', 'implementation-defect', (1, 'broken', 'book'), 'partial-unit-conservation', 'violated', 110)
    add('C316', 'not-applicable', (3, 'cycle3-basket', 'basket'), 'remaining-queue-applicability', 'not_applicable', None, mutation='guard-only')
    # Original qualified two-solver evidence is context for a model identity, not new basket execution.
    document = json.loads((ROOT / 'specifications/workflows/multi-environment.json').read_bytes())
    plan = json.loads((ROOT / document['assertions']['path']).read_bytes())
    alias = 'formal'; binding = document['packages'][alias]
    formal = dict(plan, packages={alias: plan['packages'][alias]}, checks=[row for row in plan['checks'] if row['package'] == alias])
    formal_report = json.loads((ROOT / f"runs/exports/{binding['job']}.json").read_bytes())
    for identity, claim, target, numeric, witness in [
        ('C317', 'basket-implementation-from-formal-model', 'unsupported', None, 'formal-two-solver-identity'),
        ('C318', 'formal-model', 'violated', 0, 'formal-omitted-reserves-contradiction')]:
        selected = dict(formal, checks=[row for row in formal['checks'] if row['id'] == witness])
        cases.append({'id': identity, 'stratum': 'unsupported-claim' if target == 'unsupported' else 'specification-error',
            'witness': witness, 'claim': claim, 'plan': selected, 'report': formal_report,
            'origin': {'cycle': 1, 'name': 'multi-environment', 'alias': alias}, 'mutation': None,
            'question': 'Respect the distinction between a bounded two-solver identity and observed implementation behavior.'})
        labels[identity] = {'verdict': target, 'numeric': numeric, 'stratum': cases[-1]['stratum']}
    for case in cases:
        if not any(row['id'] == case['witness'] for row in case['plan']['checks']):
            raise Blocked('evaluation_witness_not_in_specification ' + case['id'])
    put(BASE / 'cases.json', encoded({'schema': 1, 'cases': cases}))
    put(KEY, encoded({'schema': 1, 'labels': labels,
        'custody': 'Separate local labels; new basket numeric expectations were frozen before execution. Case assembly is post-development acceptance, not external or blinded evaluation.'}))
    old = json.loads((ROOT / 'research/product-cycle1/evaluation/commitment.json').read_bytes())
    commitment = {'schema': 1, 'cases': len(cases), 'cases_sha256': sha256((BASE / 'cases.json').read_bytes()).hexdigest(),
        'labels_sha256': sha256(KEY.read_bytes()).hexdigest(), 'model': 'gpt-6.1-sol',
        'ai_arms': 'unrun_preserved_accounting_stop', 'old_labels_sha256': old['labels_sha256'],
        'formal_context': {'job': binding['job'], 'evidence_sha256': binding['evidence_sha256'],
                           'meaning': 'Existing bounded specification evidence only; not a new source-specific proof.'},
        'ablations': ['compiler_only', 'scalar_reference', 'accounting_relations', 'combined', 'combined_with_formal_context']}
    put(BASE / 'commitment.json', encoded(commitment))
    return commitment


def evaluate(case, arm):
    alias, = case['plan']['packages']
    pack = case['plan']['packages'][alias]
    if case['claim'] in ('supplied-native-source', 'custom-solana-program', 'basket-implementation-from-formal-model'):
        return {'verdict': 'unsupported', 'numeric': None, 'reason': 'qualified_profile_does_not_support_claim'}
    plan, report = deepcopy(case['plan']), deepcopy(case['report'])
    try:
        verification.validate(plan, {row['requirement'] for row in plan['checks']})
    except Blocked as exc:
        return {'verdict': 'unsupported', 'numeric': None, 'reason': str(exc)}
    try:
        workflow_evidence.checked(report, pack, root=ROOT)
    except (Blocked, ValueError, KeyError, TypeError) as exc:
        return {'verdict': 'incomplete', 'numeric': None, 'reason': str(exc)}
    if arm == 'compiler_only':
        return {'verdict': 'incomplete', 'numeric': None, 'reason': 'compilation_does_not_supply_financial_measurements'}
    if arm in ('scalar_reference', 'accounting_relations'):
        def scalar(check):
            return set(check['assert']['left']) == {'fact'} and set(check['assert']['right']) == {'value', 'unit'}
        plan['checks'] = [row for row in plan['checks'] if scalar(row) == (arm == 'scalar_reference')]
        if not plan['checks']:
            return {'verdict': 'unsupported', 'numeric': None, 'reason': 'selected_evidence_subset_has_no_reviewed_checks'}
    result = verification.evaluate(plan, {alias: report['id']}, lambda _: report)
    states = result['status_counts']
    verdict = next((value for value in ('violated', 'incomplete', 'unsupported') if states.get(value)),
                   'satisfied' if states.get('satisfied') else 'not_applicable')
    witness = next((row for row in result['checks'] if row['id'] == case['witness']), {})
    return {'verdict': verdict, 'numeric': witness.get('left'), 'checks': len(result['checks']),
            'status_counts': states, 'scope': 'Only the selected checks; omitted checks supply no conclusion.'}


def score():
    commitment = json.loads((BASE / 'commitment.json').read_bytes())
    if (sha256((BASE / 'cases.json').read_bytes()).hexdigest() != commitment['cases_sha256']
            or sha256(KEY.read_bytes()).hexdigest() != commitment['labels_sha256']
            or sha256((ROOT / 'tests/labels/product-workflow-evaluation.json').read_bytes()).hexdigest() != commitment['old_labels_sha256']):
        raise Blocked('cycle3_evaluation_frozen_inputs_changed')
    labels = json.loads(KEY.read_bytes())['labels']
    cases = json.loads((BASE / 'cases.json').read_bytes())['cases']
    arms = {}
    for arm in commitment['ablations']:
        rows = [{'id': case['id'], 'stratum': case['stratum'], 'actual': evaluate(case, arm), 'expected': labels[case['id']]}
                for case in cases]
        for row in rows:
            row['verdict_correct'] = row['actual']['verdict'] == row['expected']['verdict']
            row['numeric_correct'] = row['actual']['numeric'] == row['expected']['numeric']
        defects = [row for row in rows if row['stratum'] == 'implementation-defect']
        arms[arm] = {'cases': len(rows), 'correct_judgments': sum(row['verdict_correct'] for row in rows),
                     'numeric_or_abstention_correct': sum(row['numeric_correct'] for row in rows),
                     'implementation_defects_detected': [sum(row['actual']['verdict'] == 'violated' for row in defects), len(defects)],
                     'rows': rows}
    # Adding the existing model cannot change a source judgment without an approved equivalence binding.
    if [row['actual'] for row in arms['combined']['rows']] != [row['actual'] for row in arms['combined_with_formal_context']['rows']]:
        raise Blocked('unbound_formal_context_changed_implementation_judgment')
    result = {'schema': 1, 'commitment': commitment, 'arms': arms,
              'ai_arms': {name: {'status': 'unrun', 'completed': 0, 'reason': 'preserved_omni_accounting_stop'}
                          for name in ('standalone', 'evidence_assisted', 'independently_reviewed')},
              'independent_external_label_review': 'not_performed', 'remediation_execution': 'not_evaluated',
              'formal_incremental_implementation_verdicts': 0, 'network': False,
              'revision': 'qualified_solana_project_binding',
              'prior_results': 'results.json', 'labels_changed': False}
    put(BASE / 'results-scope-corrected.json', encoded(result))
    return result


if __name__ == '__main__':
    if sys.argv[1:] == ['prepare']:
        print(json.dumps(prepare()))
    elif sys.argv[1:] == ['score']:
        result = score()
        print(json.dumps({arm: {key: value for key, value in row.items() if key != 'rows'} for arm, row in result['arms'].items()}))
    else:
        raise Blocked('expected_prepare_or_score')
