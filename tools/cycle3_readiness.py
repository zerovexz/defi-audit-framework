"""Validate original acceptance receipts and publish measured effort and engine contributions."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import assessment
import assessment_workflow
from foundation import Blocked
from phase2 import Queue
from package_preparation import encoded
from product_acceptance import put
import verification
import workflow_evidence


def readiness():
    primary = json.loads((ROOT / 'research/product-cycle3/acceptance/index.json').read_bytes())['workflows']
    additional = json.loads((ROOT / 'research/product-cycle3/acceptance/additional-index.json').read_bytes())['workflows']
    commitments = json.loads((ROOT / 'research/product-cycle3/input-commitment.json').read_bytes())
    labels = json.loads((ROOT / 'tests/labels/cycle3-basket-values.json').read_bytes())
    if sha256((ROOT / 'tests/labels/cycle3-basket-values.json').read_bytes()).hexdigest() != commitments['values_sha256']:
        raise Blocked('cycle3_value_labels_changed')
    if sha256((ROOT / labels['reference']['path']).read_bytes()).hexdigest() != labels['reference']['sha256']:
        raise Blocked('cycle3_reference_changed')
    histories, jobs, preparation = [], [], []
    queue = Queue(ROOT / 'runs/queue.sqlite3')
    with closing(queue.db):
        for cycle in (1, 2):
            names = (('accepted', 'broken', 'compile-failure', 'multi-environment', 'runtime-readers') if cycle == 1 else
                     ('cycle2-reserve', 'cycle2-vyper', 'cycle2-vyper-opposed', 'cycle2-native-pair', 'cycle2-solana'))
            for name in names:
                suffix = '-final' if cycle == 1 else ''
                saved = json.loads((ROOT / f'research/product-cycle{cycle}/acceptance/{name}{suffix}.json').read_bytes())
                current = assessment_workflow.report(ROOT, queue, saved['id'], lambda job: assessment.report(queue, job))
                if current != saved:
                    raise Blocked('prior_product_workflow_report_changed ' + name)
                histories.append({'cycle': cycle, 'name': name, 'id': saved['id'], 'unchanged': True,
                                  'assessment_sha256': saved['assessment_sha256']})
        for row in primary + additional:
            name, identity = row['name'], row['id']
            saved = json.loads((ROOT / f'research/product-cycle3/acceptance/{name}.json').read_bytes())
            count = queue.db.execute('SELECT COUNT(*) FROM task').fetchone()[0]
            assessment_workflow.execute(ROOT, queue, identity, assessment.execute, assessment.attach_scope)
            current = assessment_workflow.report(ROOT, queue, identity, lambda job: assessment.report(queue, job))
            if current != saved or queue.db.execute('SELECT COUNT(*) FROM task').fetchone()[0] != count:
                raise Blocked('cycle3_terminal_resume_changed ' + name)
            report = assessment.report(queue, next(iter(row['jobs'].values())))
            if sha256(json.dumps(report['artifact'], sort_keys=True).encode()).hexdigest() != report['evidence_hash']:
                raise Blocked('cycle3_original_export_changed')
            if report['status'] == 'completed' and name in ('cycle3-basket', 'cycle3-basket-surplus', 'cycle3-basket-derived'):
                scenario = 'surplus-recovery' if name == 'cycle3-basket-surplus' else 'dust-recovery'
                quantities = report['artifact']['observation']['tools'][-1]['observations']
                if [raw[1] for raw in quantities] != [value for _, value in labels['scenarios'][scenario]]:
                    raise Blocked('cycle3_reference_measurement_disagreement')
            tools = report['artifact'].get('observation', {}).get('tools', [])
            jobs.append({'name': name, 'workflow': identity, 'job': report['id'], 'status': report['status'],
                         'evidence_sha256': report['evidence_hash'], 'terminal_resume_unchanged': True,
                         'tools': [{key: tool[key] for key in ('tool', 'status', 'wall_ms') if key in tool} for tool in tools]})
            prepared = json.loads((ROOT / f'research/product-cycle3/preparation/{name}.json').read_bytes())
            if prepared['core_sha256_before'] != prepared['core_sha256_after'] or prepared['core_changes_for_package']:
                raise Blocked('package_required_core_edit')
            preparation.append({'name': name, 'cli_calls': len(prepared['commands']),
                'cli_wall_ms': sum(item['wall_ms'] for item in prepared['commands']),
                'command_wall_ms': [{'command': item['arguments'][0], 'ms': item['wall_ms']} for item in prepared['commands']],
                'authored_input_files': len(prepared['authored_inputs']),
                'authored_input_lines': sum(item['lines'] for item in prepared['authored_inputs']),
                'core_changes': 0, 'human_active_minutes': None,
                'fixture_specific_work': prepared['fixture_specific_work']})
    # Grade the existing formal context separately from implementation execution.
    workflow = json.loads((ROOT / 'specifications/workflows/multi-environment.json').read_bytes())
    plan = json.loads((ROOT / workflow['assertions']['path']).read_bytes())
    package = plan['packages']['formal']; binding = workflow['packages']['formal']
    report = json.loads((ROOT / f"runs/exports/{binding['job']}.json").read_bytes())
    checked = workflow_evidence.checked(report, package, expected_digest=binding['evidence_sha256'], root=ROOT)
    subset = dict(plan, packages={'formal': package}, checks=[row for row in plan['checks'] if row['package'] == 'formal'])
    formal = verification.evaluate(subset, {'formal': report['id']}, lambda _: checked)
    corrected = json.loads((ROOT / 'research/product-cycle3/evaluation/results-scope-corrected.json').read_bytes())
    ablations = {}
    for arm, body in corrected['arms'].items():
        abstentions = [row for row in body['rows'] if row['expected']['verdict'] in ('unsupported', 'incomplete', 'not_applicable')]
        ablations[arm] = {key: value for key, value in body.items() if key != 'rows'}
        ablations[arm]['appropriate_abstentions'] = [sum(row['verdict_correct'] for row in abstentions), len(abstentions)]
        ablations[arm]['strata'] = {kind: {'cases': len(rows), 'correct_judgments': sum(row['verdict_correct'] for row in rows)}
            for kind in sorted({row['stratum'] for row in body['rows']})
            for rows in [[row for row in body['rows'] if row['stratum'] == kind]]}
    result = {'schema': 1, 'preparation': preparation,
        'cli_wall_ms_range': [min(row['cli_wall_ms'] for row in preparation), max(row['cli_wall_ms'] for row in preparation)],
        'cli_wall_ms_median': statistics.median(row['cli_wall_ms'] for row in preparation),
        'manual_effort': {'human_minutes_measured': False, 'source_and_policy_artifacts_measured': True,
                          'author_independent_usability_study': False,
                          'generated_line_count_is_not_manual_typing_time': True},
        'jobs': jobs, 'prior_workflow_reports': histories, 'new_catalog_promotions': [],
        'new_financial_candidate': {'id': 'stable-basket-recovery', 'runtime': 'bounded_source_and_raw_measurement_candidate',
            'independent_specification_review': 'pending', 'catalog_state': 'unsupported_until_acceptance_review'},
        'engine_contributions': {'compiler': 'Source compilation and rejected syntax; no financial conclusion by itself.',
            'pashov': 'Source entry-point inventory; no semantic financial detection credit.',
            'forge': 'Actual token-custody, liability, queue and delivery quantities under approved operations.',
            'exact_integer_fraction': 'Separately maintained finite optimization and typed relations, including rounding and residual loss.',
            'finite_state': '19,680 queue-model settings with an opposed starvation control; no source equivalence.',
            'formal_context': {'job': report['id'], 'evidence_sha256': report['evidence_hash'], 'route': 'formal',
                'status_counts': formal['status_counts'], 'source_specific_basket_proof': False,
                'new_implementation_verdicts': 0, 'new_formal_execution': False}},
        'evidence_ablation': ablations, 'ai_arms': corrected['ai_arms'],
        'external_independent_review': 'blocked_not_performed', 'new_dependencies': 0, 'provider_requests': 0}
    put(ROOT / 'research/product-cycle3/readiness.json', encoded(result))
    return result


if __name__ == '__main__':
    result = readiness()
    print(json.dumps({'packages': len(result['preparation']), 'cli_ms_range': result['cli_wall_ms_range'],
                      'cli_ms_median': result['cli_wall_ms_median'], 'prior_reports_unchanged': len(result['prior_workflow_reports']),
                      'terminal_jobs_unchanged': len(result['jobs']), 'formal_context': result['engine_contributions']['formal_context']}))
