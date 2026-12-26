"""Obtain author-independent AI label review after all evaluating arms are complete."""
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


def prepare():
    # No evaluating session receives this label-custody packet or a follow-up message.
    if not (BASE / 'evaluation/results.json').is_file():
        raise Blocked('evaluation_must_finish_before_label_review')
    names = []
    for cycle, (_, key_path) in omni_benchmark.SUITES.items():
        cases, commitment = omni_benchmark.inputs(cycle)
        key_raw = (ROOT / key_path).read_bytes()
        if sha256(key_raw).hexdigest() != commitment['labels_sha256']:
            raise Blocked('frozen_label_key_changed')
        key = json.loads(key_raw)['expected' if cycle == 1 else 'labels']
        groups = [cases] if cycle == 1 else [cases[start:start + 6] for start in range(0, len(cases), 6)]
        for index, group in enumerate(groups, 1):
            name = f'label-review-c{cycle}-part{index}'
            value = omni_benchmark.packet(cycle, 'standalone-ai', group)
            value.update(id=name, provider='omni2', task='Act as a separate financial/specification label reviewer after evaluation completion. Independently derive each expected judgment and numeric witness, then compare with the frozen key. Identify label errors, specification ambiguities, leakage cues and limitations. Do not change labels to match model output; no evaluator outputs are supplied.',
                frozen_key={case['id']: key[case['id']] for case in group},
                output_schema={'acceptance': 'accept_bounded|reject|incomplete', 'labels': [
                    {'id': 'case ID', 'derived_verdict': 'verdict', 'derived_numeric': None, 'agrees': True,
                     'reason': 'exact source or check evidence', 'ambiguity': 'none or exact ambiguity'}],
                    'findings': [], 'limits': []})
            value['rules'] = [rule for rule in value['rules'] if 'grading keys' not in rule and 'production_assurance must' not in rule]
            value['rules'] += ['This fresh label-review session receives the frozen key explicitly; it is not an evaluating arm.',
                'No tools or execution. Separate label agreement from production/generalization claims and preserve disagreements.',
                'Output JSON only, at most 200 words per case. No prior reviewing or evaluating model responses are supplied.']
            raw = omni_benchmark.compact(value) + b'\n'
            if len(raw) > 512 << 10:
                raise Blocked('label_review_packet_too_large')
            put(BASE / 'packets' / (name + '.json'), raw)
            names.append(name)
    return {'prepared': names, 'evaluators_receive_labels': False}


def record():
    rows, checked_ids = [], set()
    for cycle in omni_benchmark.SUITES:
        cases, commitment = omni_benchmark.inputs(cycle)
        key_path = ROOT / omni_benchmark.SUITES[cycle][1]
        key_raw = key_path.read_bytes()
        if sha256(key_raw).hexdigest() != commitment['labels_sha256']:
            raise Blocked('frozen_label_key_changed')
        key = json.loads(key_raw)['expected' if cycle == 1 else 'labels']
        groups = 1 if cycle == 1 else 3
        for number in range(1, groups + 1):
            name = f'label-review-c{cycle}-part{number}'
            document, receipt = omni_benchmark.response(name)
            expected_ids = {case['id'] for case in (cases if cycle == 1 else cases[(number - 1) * 6:number * 6])}
            actual_ids = [item['id'] for item in document['labels']]
            if set(actual_ids) != expected_ids or len(actual_ids) != len(expected_ids) or checked_ids & expected_ids:
                raise Blocked('label_review_duplicate_or_missing_cases')
            checked_ids.update(expected_ids)
            for item in document['labels']:
                agrees = (item['derived_verdict'] == key[item['id']]['verdict']
                    and item['derived_numeric'] == key[item['id']]['numeric']
                    and (item['derived_numeric'] is None or type(item['derived_numeric']) is int))
                if item['agrees'] is not agrees:
                    raise Blocked('label_review_claimed_agreement_disagrees')
            rows.append({'id': name, 'response_sha256': receipt['response_sha256'], 'review': document})
    result = {'schema': 1, 'reviews': rows, 'original_labels_changed': False,
        'independence': 'Fresh tool-free author-independent AI sessions after evaluation completion, same model/provider family; no independent human custodian.',
        'evaluators_received_keys': False,
        'agreement': sum(row.get('agrees') is True for item in rows for row in item['review'].get('labels', [])),
        'reviewed_labels': sum(len(item['review'].get('labels', [])) for item in rows)}
    put(BASE / 'evaluation/label-review.json', encoded(result))
    return {key: value for key, value in result.items() if key != 'reviews'}


if __name__ == '__main__':
    if sys.argv[1:] not in (['prepare'], ['record']):
        raise Blocked('expected_prepare_or_record')
    print(json.dumps(prepare() if sys.argv[1] == 'prepare' else record()))
