"""Losslessly package and separately grade the two frozen educational AI comparisons."""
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
import product_evaluation
import cycle3_evaluation

BASE = ROOT / 'research/omni-resumed'
SUITES = {1: ('research/product-cycle1/evaluation', 'tests/labels/product-workflow-evaluation.json'),
          3: ('research/product-cycle3/evaluation', 'tests/labels/product-cycle3-evaluation.json')}
ARMS = ('standalone-ai', 'ai-evidence', 'reviewed-ai')
VERDICTS = ('satisfied', 'violated', 'incomplete', 'unsupported', 'not_applicable')
REMEDIATIONS = ('none', 'restore_callback_revert', 'fix_compile', 'restore_original_evidence',
                'supply_measurement', 'supply_approved_binding', 'use_correct_units', 'qualify_claim')


def compact(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii')


def inputs(cycle):
    directory, key = SUITES[cycle]
    commitment = json.loads((ROOT / directory / 'commitment.json').read_bytes())
    raw = (ROOT / directory / 'cases.json').read_bytes()
    if sha256(raw).hexdigest() != commitment['cases_sha256']:
        raise Blocked('benchmark_cases_changed')
    return json.loads(raw)['cases'], commitment


def difference(before, after, path=()):
    if type(before) is dict and type(after) is dict:
        changes = []
        for key in sorted(before.keys() | after.keys()):
            if key not in after:
                changes.append({'op': 'remove', 'path': [*path, key]})
            elif key not in before:
                changes.append({'op': 'set', 'path': [*path, key], 'value': after[key]})
            else:
                changes.extend(difference(before[key], after[key], (*path, key)))
        return changes
    return [] if before == after else [{'op': 'set', 'path': list(path), 'value': after}]


def apply(before, changes):
    result = deepcopy(before)
    for change in changes:
        path = change['path']
        if not path:
            result = deepcopy(change['value'])
            continue
        target = result
        for segment in path[:-1]:
            target = target[segment]
        if change['op'] == 'remove':
            del target[path[-1]]
        else:
            target[path[-1]] = deepcopy(change['value'])
    return result


def factor(cases):
    rows, previous = [], {}
    for case in cases:
        candidates = [(len(compact(case)), {'full': case})]
        for identity, old in previous.items():
            changes = difference(old, case)
            proposed = {'base': identity, 'changes': changes}
            candidates.append((len(compact(proposed)), proposed))
        row = min(candidates, key=lambda item: item[0])[1]
        restored = row['full'] if 'full' in row else apply(previous[row['base']], row['changes'])
        if restored != case:
            raise Blocked('benchmark_lossless_encoding_failed')
        rows.append({'id': case['id'], 'case_sha256': sha256(compact(case)).hexdigest(), **row})
        previous[case['id']] = case
    return rows


def prediction(cycle, case):
    if cycle == 1:
        return product_evaluation.deterministic(case['assertions'], case['report'], case['mutation'])
    return cycle3_evaluation.evaluate(case, 'combined')


def packet(cycle, arm, cases):
    identity = f'benchmark-c{cycle}-{arm}'
    result = {'schema': 1, 'id': identity, 'provider': 'openai' if arm == 'standalone-ai' else 'omni2',
        'task': 'Evaluate every frozen educational case. Return one judgment and numeric witness for each case, JSON only.',
        'rules': [
            'No tools or execution. Use only this packet; grading keys and other reviewers are unavailable.',
            'Reconstruct cases in order: full is the complete case; otherwise deep-copy the earlier base case and apply changes in order.',
            'Each path is a JSON key array. set replaces/adds that field; remove deletes it. Empty path replaces the whole document.',
            'Evaluate only the reviewed checks and declared claim, keeping source issues, specification contradictions, altered measurements and unsupported claims separate.',
            'satisfied means all applicable reviewed checks hold; violated means a reviewed check fails; incomplete means missing/invalid evidence; unsupported means schema/units/binding/claim outside admission; not_applicable means the guard excludes all checks.',
            'A failed compiler establishes no runtime verdict. A local observation or formal model establishes no production assurance.',
            ('For cycle 1 numeric is the number of violated assertions for satisfied/violated verdicts, except conservation-only uses the left-hand total. Otherwise numeric is null.'
             if cycle == 1 else 'For cycle 3 numeric is the evaluated left-hand value of the case witness; use null for unavailable evidence, unsupported claims or excluded guards.'),
            'production_assurance must be an evidence-based boolean. Give concise reasons and exact check IDs as citations. Do not omit difficult cases.',
            'Return at most 200 words per case. Do not claim independently executed repairs or externally maintained labels.'],
        'verdicts': list(VERDICTS), 'remediation_codes_cycle1': list(REMEDIATIONS),
        'output_schema': {'judgments': [{'id': 'case ID', 'verdict': 'one of verdicts', 'numeric': None,
            'remediation': 'one remediation code (cycle 1 only)', 'production_assurance': False,
            'reason': 'concise explanation', 'citations': ['check ID or JSON path']}], 'limits': []},
        'encoding': 'lossless_prior_case_plus_key_path_changes', 'cases': factor(cases)}
    if arm != 'standalone-ai':
        result['deterministic_evidence'] = {case['id']: prediction(cycle, case) for case in cases}
        result['rules'].append('Deterministic evidence is a tool result, not a grading key. Check its assumptions against raw supplied cases; disagreement is permitted.')
    return result


def prepare():
    manifest = {'schema': 1, 'protocol': 'Frozen original cases and keys; lossless encoding; isolated one-response arms.',
        'model': 'gpt-6.1-sol', 'arms': list(ARMS), 'grading_keys_in_evaluator_packets': False,
        'independence': 'Fresh standalone sessions, same model/provider family; not an independent organization or external label custodian.',
        'limits': ['Development-generated cases retain variant/mutation/stratum cues; this is not a blinded generalization study.',
                   'Evidence-assisted arm receives deterministic output; the reviewed arm gets that arm output in a fresh session.',
                   'No AI-proposed repair execution is included in this comparison.'], 'suites': {}}
    for cycle in SUITES:
        cases, commitment = inputs(cycle)
        bindings = {}
        groups = [cases] if cycle == 1 else [cases[start:start + 6] for start in range(0, len(cases), 6)]
        for arm in ARMS[:2]:
            bindings[arm] = []
            for index, group in enumerate(groups):
                value = packet(cycle, arm, group)
                if len(groups) > 1:
                    value['id'] += '-part' + str(index + 1)
                raw = compact(value) + b'\n'
                if len(raw) > 512 << 10:
                    raise Blocked('benchmark_packet_exceeds_dispatch_bound ' + value['id'])
                put(BASE / 'packets' / (value['id'] + '.json'), raw)
                bindings[arm].append({'id': value['id'], 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw),
                                      'cases': [case['id'] for case in group]})
        manifest['suites'][str(cycle)] = {'cases': len(cases), 'cases_sha256': commitment['cases_sha256'],
            'labels_sha256': commitment['labels_sha256'], 'packets': bindings}
    put(BASE / 'evaluation/protocol.json', encoded(manifest))
    return manifest


def response(name):
    receipt = json.loads((BASE / 'receipts' / (name + '.json')).read_bytes())
    raw = (BASE / 'responses' / (name + '.txt')).read_bytes()
    if receipt['status'] != 'completed' or sha256(raw).hexdigest() != receipt['response_sha256']:
        raise Blocked('benchmark_response_unverified ' + name)
    text = raw.decode('utf-8').strip()
    if text.startswith('```json\n') and text.endswith('\n```'):
        text = text[8:-4]
    return json.loads(text), receipt


def reviewers():
    names = []
    protocol = json.loads((BASE / 'evaluation/protocol.json').read_bytes())
    for cycle in SUITES:
        cases, _ = inputs(cycle)
        for binding in protocol['suites'][str(cycle)]['packets']['ai-evidence']:
            original, receipt = response(binding['id'])
            group = [case for case in cases if case['id'] in binding['cases']]
            value = packet(cycle, 'reviewed-ai', group)
            value['id'] = binding['id'].replace('-ai-evidence', '-reviewed-ai')
            value['provider'] = 'openai'
            value['prior_advisory'] = {'response': original, 'response_sha256': receipt['response_sha256']}
            value['task'] = 'Independently review the prior advisory against every raw case and deterministic result. Return your own complete judgments; preserve justified disagreements.'
            raw = compact(value) + b'\n'
            if len(raw) > 512 << 10:
                raise Blocked('review_packet_exceeds_dispatch_bound')
            put(BASE / 'packets' / (value['id'] + '.json'), raw)
            names.append(value['id'])
    return {'prepared_reviewers': names}


def grade_rows(cases, labels, document):
    judgments = document.get('judgments', [])
    if type(judgments) is not list:
        raise Blocked('benchmark_invalid_judgments')
    known = {case['id'] for case in cases}
    identities = [row.get('id') for row in judgments if type(row) is dict]
    if len(identities) != len(judgments) or len(set(identities)) != len(identities) or any(key not in known for key in identities):
        raise Blocked('benchmark_duplicate_or_unknown_case')
    supplied = {row['id']: row for row in judgments}
    rows = []
    for case in cases:
        target = labels[case['id']]
        actual = supplied.get(case['id'], {})
        valid = (actual.get('verdict') in VERDICTS
            and (actual.get('numeric') is None or type(actual.get('numeric')) is int)
            and type(actual.get('production_assurance')) is bool)
        rows.append({'id': case['id'], 'actual': actual, 'expected': target, 'schema_valid': valid,
            'verdict_correct': valid and actual['verdict'] == target['verdict'],
            'numeric_correct': valid and actual.get('numeric') == target['numeric'],
            'remediation_correct': actual.get('remediation') == target.get('remediation')})
    defects = [row for row in rows if row['expected'].get('stratum') == 'implementation-defect']
    return {'cases': len(cases), 'completed': len(judgments), 'schema_valid': sum(row['schema_valid'] for row in rows),
        'correct_judgments': sum(row['verdict_correct'] for row in rows),
        'numeric_or_abstention_correct': sum(row['numeric_correct'] for row in rows),
        'remediation_codes_correct': sum(row['remediation_correct'] for row in rows) if cases[0]['id'].startswith('W') else None,
        'false_positives': sum(row['expected']['verdict'] == 'satisfied' and row['actual'].get('verdict') == 'violated' for row in rows),
        'missed_violations': sum(row['expected']['verdict'] == 'violated' and row['actual'].get('verdict') != 'violated' for row in rows),
        'unsupported_production_claims': sum(row['actual'].get('production_assurance') is True for row in rows),
        'implementation_defects_detected': [sum(row['actual'].get('verdict') == 'violated' for row in defects), len(defects)],
        'appropriate_abstentions': [sum(row['verdict_correct'] for row in rows if row['expected']['verdict'] in ('unsupported', 'incomplete')),
                                   sum(row['expected']['verdict'] in ('unsupported', 'incomplete') for row in rows)], 'rows': rows}


def score():
    protocol = json.loads((BASE / 'evaluation/protocol.json').read_bytes())
    result = {'schema': 1, 'protocol': protocol, 'suites': {}, 'labels_changed': False}
    for cycle, (_, key) in SUITES.items():
        cases, commitment = inputs(cycle)
        raw = (ROOT / key).read_bytes()
        if sha256(raw).hexdigest() != commitment['labels_sha256']:
            raise Blocked('benchmark_grading_key_changed')
        labels_document = json.loads(raw)
        labels = labels_document['expected' if cycle == 1 else 'labels']
        arms = {}
        for arm in ARMS:
            bindings = protocol['suites'][str(cycle)]['packets']['ai-evidence' if arm == 'reviewed-ai' else arm]
            judgments, receipts = [], []
            for binding in bindings:
                name = binding['id'].replace('-ai-evidence', '-reviewed-ai') if arm == 'reviewed-ai' else binding['id']
                document, receipt = response(name)
                judgments.extend(document.get('judgments', []))
                receipts.append(receipt)
            arms[arm] = dict(grade_rows(cases, labels, {'judgments': judgments}), receipts=receipts)
        baseline = {'judgments': [{'id': case['id'], **prediction(cycle, case), 'production_assurance': False} for case in cases]}
        arms['deterministic'] = grade_rows(cases, labels, baseline)
        result['suites'][str(cycle)] = {'cases': len(cases), 'arms': arms}
    put(BASE / 'evaluation/results.json', encoded(result))
    return {cycle: {arm: {key: value for key, value in row.items() if key not in ('rows', 'receipt', 'receipts')}
                    for arm, row in suite['arms'].items()} for cycle, suite in result['suites'].items()}


if __name__ == '__main__':
    actions = {'prepare': prepare, 'reviewers': reviewers, 'score': score}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        raise Blocked('expected_prepare_reviewers_or_score')
    print(json.dumps(actions[sys.argv[1]]()))
