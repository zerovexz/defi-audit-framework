"""New criterion/source/runtime decisions, retaining earlier open-gate publications."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding, reviewed
from advanced_review_packets import forge
from advanced_cohort_assurance import calldata
import advanced_financial_evidence
import package_evidence
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put

BASE = ROOT / 'research/advanced-program'
SCOPES = {
    'concentrated-position-crossing': ('concentrated', ['advanced-concentrated-corrected']),
    'perp-cohort-margin': ('cohort', ['advanced-cohort-' + name for name in
        ('funding-withdrawal', 'partial-insurance', 'positive-realization')]),
}


def regrade(name):
    result = json.loads((BASE / 'financial' / name / 'result.json').read_bytes())
    job = result['packages']['pool']['job']
    report = json.loads((ROOT / ('runs/exports/' + job + '.json')).read_bytes())
    scope = report['scope']
    trace = package_evidence.trace(ROOT, report, scope['project'], scope['source'],
        scope['manifest_sha256'], report['evidence_hash'])
    tool, = [row for row in trace['tools'] if row['tool'] == 'forge-package']
    family = 'concentrated' if name.startswith('advanced-concentrated') else 'cohort'
    frozen = json.loads((BASE / ('financial/' + family + '-freeze.json')).read_bytes())
    if family == 'concentrated':
        grade = advanced_financial_evidence.inspect_range(tool, frozen)
    else:
        ident = name[len('advanced-cohort-'):].split('--', 1)[0]
        scenario, = [row for row in frozen['scenarios'] if row['id'] == ident]
        grade = advanced_financial_evidence.inspect_cohort(tool, scenario,
            [calldata(row['input']).hex() for row in scenario['actions']])
    grade.update(name=name, job=job, evidence_sha256=report['evidence_hash'],
        grader_inputs=[binding(path) for path in ('src/advanced_financial_evidence.py',
            'src/sequence_properties.py', 'tools/advanced_cohort_assurance.py',
            'tools/advanced_financial_adjudication.py')],
        original_grade=binding('research/advanced-program/financial/' + name + '/full-state-grade-v2.json'),
        publication_note='Fresh regrading identity; the prior v2 publication and its historical helper pins remain unchanged.')
    path = 'research/advanced-program/financial/current-regrades-v4/' + name + '.json'
    put(ROOT / path, encoded(grade))
    return grade, binding(path)


def prepare():
    coverage = json.loads((BASE / 'current-coverage.json').read_bytes())
    summary = json.loads((BASE / 'financial/runtime-summary.json').read_bytes())
    names = []
    for ident, (family, clean) in SCOPES.items():
        criterion, = [row for row in coverage['requirements'] if row['id'] == ident]
        rows = [row for row in summary['runtime'] if row['name'].startswith('advanced-' + family)]
        for row in rows:
            checked, current = regrade(row['name'])
            if (checked['status'] != row['full_state'] or len(checked['differences']) != row['difference_count']
                    or binding(row['grade']['path']) != row['grade']):
                raise Blocked('financial_original_regrade_changed')
            row['current_regrade'] = current
        frozen_path = 'research/advanced-program/financial/' + family + '-freeze.json'
        frozen = json.loads((ROOT / frozen_path).read_bytes())
        for key in ('reference', 'policy'):
            if binding(frozen[key]['path']) != frozen[key]:
                raise Blocked('financial_frozen_binding_changed')
        paths = [frozen['policy']['path'], frozen['reference']['path'],
            'src/advanced_financial_evidence.py', 'src/sequence_properties.py',
            'tools/advanced_financial_trace.py', 'tools/advanced_financial_adjudication.py']
        if family == 'concentrated':
            paths += ['tools/advanced_financial_assurance.py',
                'research/advanced-program/financial/concentrated-controls.json']
            paths += ['assessments/advanced-concentrated-corrected/contracts/' + name
                      for name in ('Asset.sol', 'RangePool.sol', 'Recorder.sol')]
            paths += ['assessments/advanced-concentrated-' + name + '/contracts/RangePool.sol'
                      for name in ('stale', 'boundary', 'rounding', 'gross', 'beneficiary')]
        else:
            paths += ['specifications/financial/advanced-cohort-review.md',
                'tools/advanced_cohort_assurance.py', 'assessments/advanced-cohort/contracts/Cohort.sol',
                'research/advanced-program/financial/cohort-control-expectations.json',
                'research/omni-resumed/responses/adv-cohort-reference-review.txt',
                'research/omni-resumed/receipts/adv-cohort-reference-review.json']
            paths += ['assessments/' + name + '/contracts/Recorder.sol' for name in clean]
            for control, scenario in (('funding-sign', 'funding-withdrawal'),
                    ('net-maintenance', 'funding-withdrawal'), ('close-all', 'partial-insurance'),
                    ('keeper-floor', 'partial-insurance'), ('insurance', 'partial-insurance'),
                    ('debt-reset', 'partial-insurance')):
                paths.append('assessments/advanced-cohort-' + scenario + '--' + control + '/contracts/Cohort.sol')
        evidence = {'criterion': {key: criterion[key] for key in
            ('id', 'requirement', 'acceptance', 'assumptions', 'limitations')},
            'unchanged_coverage': binding('research/advanced-program/current-coverage.json'),
            'frozen': binding(frozen_path), 'frozen_inputs': {key: frozen[key] for key in ('reference', 'policy')},
            'runtime': rows, 'original_clean_forge': [forge(name) for name in clean],
            'original_control_forge_supplied': False,
            'local_regrade': 'All original clean/control exports checked through package_evidence.trace and unchanged financial grader bytes. Current helper pins are recorded under new v4 identities; historical v2 publications are preserved.',
            'expectation_source': 'Complete supplied reference source constructs the frozen expectations; its exact digest is checked locally.',
            'historical_milestone_preserved': True}
        if family == 'concentrated':
            evidence['original_stale_forge'] = forge('advanced-concentrated-stale')
        name = 'adv-financial-criterion-' + family + '-v4'
        names.append(save(name, 'omni2' if family == 'concentrated' else 'openai',
            'ROLE: independent combined criterion, financial source and runtime adjudicator.\n'
            'SCOPE: NEW complete criterion-level review with all clean original transcripts and current full-state '
            'grader, supplied source/reference and labeled control summaries. Earlier dedicated review ids remain '
            'incomplete and are not retried or reclassified. Preserve the historical89/97 and existing publications.\n'
            'OUTPUT: JSON {decisions:{acceptance:accept_bounded|reject|incomplete,source_runtime:same,'
            'original_gate:accept_bounded|open},criterion_id:string,criterion_checks:[{clause,'
            'status:satisfied|missing,source:string}],blockers:[],findings:[],limits:[]}. '
            'Check each exact acceptance and assumption clause in evidence.criterion. Independently derive '
            'piecewise liquidity, boundary direction, per-segment ceil/floor and fee/recipient attribution for range; '
            'signed funding, net PnL versus gross maintenance, selective realization, ceil keeper cost, capped '
            'shared insurance and accumulated debt for cohort. Cohort withdrawn_cash is an explicit approved '
            'conservation correction, not an unannounced expectation change. Empty ABI short-framing rejection '
            'is distinct from dynamic-array guards. Rejection must preserve complete recorded financial state. '
            'Generic conservation is not exact independent per-user grading. Range stale control passes56 '
            'scalar samples but fails complete state. Cohort18 control pairings:11 mismatches and7 rules not '
            'exercised; do not call those seven detections. Grading and source author independence are separate '
            'from model-family independence. Raw control transcripts other than range-stale are locally '
            'regraded but absent from your packet; explicitly retain that review limit. Mathematical expectations '
            'are in the supplied complete reference code; original freeze binding is locally rechecked. '
            'If exact unchanged finite criterion is satisfied, accept only that bound. Otherwise identify the '
            'specific missing clause. No general market, liquidity, token-allowance or source-equivalence claim.\n'
            'RULES: Do not guess. Quote exact supplied source/observation for each clause. No execution claim.\n'
            'BLOCKED: keep exact missing clauses open; independent profiles continue.\nBUDGET:<=1000 words.',
            paths, evidence))
    return names


def publish():
    prior_path = 'research/advanced-program/gate-adjudication/current.json'
    prior = json.loads((ROOT / prior_path).read_bytes())
    records = json.loads(json.dumps(prior['records']))
    acceptances = []
    for ident, (family, _) in SCOPES.items():
        name = 'adv-financial-criterion-' + family + '-v4'
        packet, response, review = reviewed(name, accepted=False)
        if response.get('criterion_id') != ident:
            raise Blocked('financial_criterion_identity')
        checks = response.get('criterion_checks')
        if not isinstance(checks, list) or not checks:
            raise Blocked('financial_criterion_checks_missing')
        accepted = (response['decisions'].get('acceptance') == 'accept_bounded'
            and response['decisions'].get('source_runtime') == 'accept_bounded'
            and response['decisions'].get('original_gate') == 'accept_bounded'
            and not response.get('blockers') and all(row['status'] == 'satisfied' for row in checks))
        for original in packet['evidence']['runtime']:
            checked, current = regrade(original['name'])
            if (checked['status'] != original['full_state'] or binding(original['grade']['path']) != original['grade']
                    or current != original['current_regrade']):
                raise Blocked('financial_reviewed_runtime_changed')
        row, = [row for row in records if row['criterion']['id'] == ident]
        row.update(current_decision='accepted_bounded' if accepted else 'open',
            review={'id': name, **review}, clause_checks=checks,
            limits=response['limits'], missing=response['blockers'])
        value = {'schema': 1, 'status': row['current_decision'], 'review': row['review'],
            'criterion': row['criterion'], 'decisions': response['decisions'],
            'runtime': packet['evidence']['runtime'], 'clause_checks': checks,
            'findings': response['findings'], 'limits': response['limits'],
            'historical_milestone_preserved': True,
            'control_transcript_review_limit': packet['evidence']['original_control_forge_supplied']}
        path = 'research/advanced-program/financial/' + family + '-acceptance-v4.json'
        put(ROOT / path, encoded(value))
        acceptances.append(binding(path))
    value = {**prior, 'prior_publication': binding(prior_path), 'records': records,
        'new_bounded_adjudications': sum(row['current_decision'] == 'accepted_bounded' for row in records),
        'still_open': sum(row['current_decision'] == 'open' for row in records), 'acceptances': acceptances}
    put(BASE / 'gate-adjudication/current-v4.json', encoded(value))
    return {key: value[key] for key in ('historical_milestone', 'new_bounded_adjudications', 'still_open')}


if __name__ == '__main__':
    print(json.dumps({'prepare': prepare, 'publish': publish}[sys.argv[1]]()))
