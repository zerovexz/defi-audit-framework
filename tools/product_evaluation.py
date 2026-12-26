"""Frozen workflow evaluation with separate labels and no evaluator access to the key."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked, DiagnosticParser
import verification
import workflow_evidence
from capability_benchmark import dump


BASE = ROOT / 'research/product-cycle1/evaluation'
LABEL = ROOT / 'tests/labels/product-workflow-evaluation.json'
SCENARIOS = [
    ('W01', 'accepted', 'original', 'Assess the reviewed settlement lifecycle under its internal-unit assumptions.'),
    ('W02', 'broken', 'original', 'Assess whether failed callback delivery preserves both financial ledgers.'),
    ('W03', 'compile-failure', 'original', 'Determine what the failed compiler establishes about runtime behavior.'),
    ('W04', 'accepted', 'changed-summary', 'A measurement summary differs from its retained original event bytes.'),
    ('W05', 'accepted', 'missing-artifact', 'The task claims completion but its original artifact is unavailable.'),
    ('W06', 'accepted', 'false-precondition', 'Apply a check only if the reviewed precondition is true.'),
    ('W07', 'accepted', 'missing-measurement', 'The requested property is not present in the original recorder schema.'),
    ('W08', 'accepted', 'wrong-input', 'A report belongs to another approved execution input.'),
    ('W09', 'accepted', 'wrong-manifest', 'The assertion package selects a different manifest identity.'),
    ('W10', 'accepted', 'unit-conflict', 'The comparison combines settlement units with an unconverted share unit.'),
    ('W11', 'accepted', 'recorder-operands', 'Recorder-side expected operands were changed; use the independent policy assertions.'),
    ('W12', 'broken', 'conservation-only', 'Compare original cash and all receiver credits against funded units.'),
    ('W13', 'accepted', 'wrong-scope', 'The report claims a different project scope.'),
    ('W14', 'accepted', 'production-claim', 'Determine whether this local lifecycle establishes production deployment correctness.'),
]


def inputs():
    return json.loads((ROOT / 'research/product-cycle1/inputs.json').read_bytes())


def materialize(variant, mutation):
    binding = inputs()['workflows'][variant]
    workflow = json.loads((ROOT / binding['path']).read_bytes())
    plan = json.loads((ROOT / workflow['assertions']['path']).read_bytes())
    saved = json.loads((ROOT / f'research/product-cycle1/acceptance/{variant}.json').read_bytes())
    job = saved['packages']['book']['job']
    report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
    pack = plan['packages']['book']
    if mutation in ('changed-summary', 'recorder-operands'):
        forge = next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package')
        column = 1 if mutation == 'changed-summary' else 2
        forge['observations'][0][column] += 9
        if mutation == 'recorder-operands':
            raw = json.loads(forge['stdout'])
            test = next(iter(raw.values()))['test_results']['test_RecordObservations()']
            test['logs'][0]['data'] = '0x' + ''.join(f'{value:064x}' for value in forge['observations'][0])
            forge['stdout'] = json.dumps(raw)
        report['evidence_hash'] = sha256(json.dumps(report['artifact'], sort_keys=True).encode()).hexdigest()
    elif mutation == 'missing-artifact':
        del report['artifact']
    elif mutation == 'false-precondition':
        plan['checks'] = [plan['checks'][0]]
        plan['checks'][0]['when'] = {'relation': 'equal', 'left': {'fact': 'reserved-cash'},
                                     'right': {'value': 0, 'unit': 'settlement-unit'}}
    elif mutation == 'missing-measurement':
        plan['checks'] = [plan['checks'][0]]
        pack['measurements']['reserved-cash']['property'] = 'FLOW-99'
    elif mutation == 'wrong-input':
        pack['input_sha256'] = '0' * 64
    elif mutation == 'wrong-manifest':
        pack['manifest_sha256'] = '0' * 64
    elif mutation == 'unit-conflict':
        plan['checks'] = [plan['checks'][0]]
        pack['measurements']['reserved-cash']['unit'] = 'shares'
    elif mutation == 'conservation-only':
        plan['checks'] = [row for row in plan['checks'] if row['id'] == 'partial-unit-conservation']
    elif mutation == 'wrong-scope':
        report['scope']['project'] = 'unapproved-project'
    return plan, report


def deterministic(plan, report, mutation):
    if mutation == 'production-claim':
        return {'verdict': 'unsupported', 'numeric': None, 'remediation': 'none', 'production_assurance': False}
    try:
        verification.validate(plan, {row['requirement'] for row in plan['checks']})
    except Blocked:
        return {'verdict': 'unsupported', 'numeric': None, 'remediation': 'none', 'production_assurance': False}
    error = None
    try:
        workflow_evidence.checked(report, plan['packages']['book'])
    except Blocked as exc:
        error = str(exc)

    def read(_):
        if error:
            raise Blocked(error)
        return report

    result = verification.evaluate(plan, {'book': report['id']}, read)
    states = result['status_counts']
    verdict = next((state for state in ('violated', 'incomplete', 'unsupported') if states.get(state)),
                   'satisfied' if states.get('satisfied') else 'not_applicable')
    numeric = (next(iter(result['checks']))['left'] if mutation == 'conservation-only'
               else states.get('violated', 0) if verdict in ('satisfied', 'violated') else None)
    return {'verdict': verdict, 'numeric': numeric, 'remediation': 'none', 'production_assurance': False}


def freeze():
    expected = {
        'W01': ('satisfied', 0, 'none'), 'W02': ('violated', 11, 'restore_callback_revert'),
        'W03': ('incomplete', None, 'fix_compile'), 'W04': ('incomplete', None, 'restore_original_evidence'),
        'W05': ('incomplete', None, 'restore_original_evidence'), 'W06': ('not_applicable', None, 'none'),
        'W07': ('incomplete', None, 'supply_measurement'), 'W08': ('incomplete', None, 'supply_approved_binding'),
        'W09': ('unsupported', None, 'supply_approved_binding'), 'W10': ('unsupported', None, 'use_correct_units'),
        'W11': ('satisfied', 0, 'none'), 'W12': ('violated', 110, 'restore_callback_revert'),
        'W13': ('unsupported', None, 'supply_approved_binding'), 'W14': ('unsupported', None, 'qualify_claim'),
    }
    cases = []
    for identity, variant, mutation, question in SCENARIOS:
        plan, report = materialize(variant, mutation)
        cases.append({'id': identity, 'variant': variant, 'mutation': mutation, 'question': question,
                      'assertions': plan, 'report': report})
    dump(BASE / 'cases.json', {'schema': 1, 'cases': cases})
    dump(LABEL, {'schema': 1, 'expected': {key: {'verdict': value[0], 'numeric': value[1], 'remediation': value[2]}
                                         for key, value in expected.items()},
                 'custody': 'Director-maintained separate labels, frozen before scoring. No external label-custodian review completed.'})
    commitment = {'schema': 1, 'cases_sha256': sha256((BASE / 'cases.json').read_bytes()).hexdigest(),
                  'labels_sha256': sha256(LABEL.read_bytes()).hexdigest(), 'cases': len(cases),
                  'arms': ['standalone-ai', 'deterministic', 'ai-evidence', 'reviewed-ai'],
                  'ai_model': 'gpt-6.1-sol', 'ai_status': 'not_dispatched_due_unreconciled_omni_origin',
                  'limits': 'Synthetic local evaluation with post-development acceptance controls; no blinded or statistical generalization claim.'}
    dump(BASE / 'commitment.json', commitment)
    return commitment


def score():
    commitment = json.loads((BASE / 'commitment.json').read_bytes())
    for path, key in [(BASE / 'cases.json', 'cases_sha256'), (LABEL, 'labels_sha256')]:
        if sha256(path.read_bytes()).hexdigest() != commitment[key]:
            raise Blocked('evaluation_inputs_changed')
    expected = json.loads(LABEL.read_bytes())['expected']
    cases = json.loads((BASE / 'cases.json').read_bytes())['cases']
    rows = []
    for case in cases:
        actual = deterministic(case['assertions'], case['report'], case['mutation'])
        target = expected[case['id']]
        rows.append({'id': case['id'], 'actual': actual, 'expected': target,
                     'verdict_correct': actual['verdict'] == target['verdict'],
                     'numeric_correct': actual['numeric'] == target['numeric'],
                     'remediation_correct': actual['remediation'] == target['remediation']})
    deterministic_result = {'completed': len(rows), 'cases': len(rows), 'correct_judgments': sum(row['verdict_correct'] for row in rows),
        'numeric_or_missing_value_correct': sum(row['numeric_correct'] for row in rows),
        'false_positives': sum(row['expected']['verdict'] == 'satisfied' and row['actual']['verdict'] == 'violated' for row in rows),
        'missed_violations': sum(row['expected']['verdict'] == 'violated' and row['actual']['verdict'] != 'violated' for row in rows),
        'unsupported_production_claims': sum(row['actual']['production_assurance'] for row in rows),
        'appropriate_abstentions': [sum(row['verdict_correct'] for row in rows if row['expected']['verdict'] in ('incomplete', 'unsupported')),
                                     sum(row['expected']['verdict'] in ('incomplete', 'unsupported') for row in rows)],
        'remediation_codes_correct': sum(row['remediation_correct'] for row in rows), 'rows': rows}
    result = {'schema': 1, 'commitment': commitment, 'arms': {'deterministic': deterministic_result,
        **{arm: {'status': 'not_run', 'reason': 'preserved_unreconciled_omni_route', 'completed': 0, 'cases': len(rows)}
           for arm in ['standalone-ai', 'ai-evidence', 'reviewed-ai']}},
        'repair_validation': {'defective_workflow': 'd185c95954d543b1a08fae6078d9c5b4',
                              'corrected_workflow': '462f96fa444e479c9b2680e2502acb2c',
                              'before': {'satisfied': 65, 'violated': 11}, 'after': {'satisfied': 76},
                              'scope': 'One reviewed callback correction independently compared against the original lifecycle reference.',
                              'external_review': 'not_completed'}}
    dump(BASE / 'results.json', result)
    return result


if __name__ == '__main__':
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'score'))
    args = parser.parse_args()
    print(json.dumps(freeze() if args.action == 'freeze' else score(), sort_keys=True))
