"""Adjudicate label review, executed repairs and method costs without altering frozen scores."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding, reviewed
import advanced_source_evaluation as evaluation
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import package_evidence

BASE = evaluation.BASE


def labels_checked(public, private, response):
    ids = [row['id'] for row in public['cases']]
    labels = private['labels']
    records = response.get('records')
    if (len(ids) != len(set(ids)) or len(labels) != len(ids)
            or {row['id'] for row in labels} != set(ids)
            or type(records) is not list or len(records) != len(ids)
            or {row['id'] for row in records} != set(ids)
            or response.get('decisions', {}).get('acceptance') != 'accept_bounded'
            or response.get('blockers')):
        raise Blocked('evaluation_independent_label_review_required')
    by_id = {row['id']: row for row in records}
    for label in labels:
        row = by_id[label['id']]
        if (type(label['source_defect']) is not bool or row.get('label_supported') is not True
                or (label['source_defect'] and row.get('repair_supported') is not True)
                or (not label['source_defect'] and row.get('repair_supported') is not None)):
            raise Blocked('evaluation_label_or_repair_veto')
    return {row['id']: row for row in labels}


def public_packet_checked(packet, public, private):
    allowed = {evaluation.POLICY, 'research/advanced-program/evaluation/source-batch4/public.json'}
    if set(packet['files']) != allowed:
        raise Blocked('evaluation_unexpected_evaluator_file')
    def strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for key, item in value.items():
                yield str(key)
                yield from strings(item)
        elif isinstance(value, list):
            for item in value:
                yield from strings(item)
    text = list(strings(packet))
    if (any('private-labels.json' in value or value == 'source_defect' for value in text)
            or any(row['repair'] and any(row['repair'] in value for value in text) for row in private['labels'])):
        raise Blocked('evaluation_private_label_leak')
    ids = {row['id'] for row in public['cases']}
    rows = packet.get('evidence', {}).get('verified_tool_evidence')
    if rows is not None and (len(rows) != len(ids) or {row['id'] for row in rows} != ids):
        raise Blocked('evaluation_tool_evidence_case_set')
    return {'case_count': len(ids), 'files': sorted(allowed), 'private_labels_in_packet': False,
        'limit': 'Checks explicit frozen private payloads and admitted file set; not an organizational custody or model-memory guarantee.'}


def execution(ident, *, repair=False):
    public, _ = evaluation.public()
    case, = [row for row in public['cases'] if row['id'] == ident]
    name = 'adv-he4v2-' + ident + ('-repair' if repair else '')
    path = BASE / name / 'result.json'
    result = json.loads(path.read_bytes())
    export = json.loads((ROOT / result['evidence']['path']).read_bytes())
    if binding(result['evidence']['path']) != result['evidence']:
        raise Blocked('evaluation_runtime_export_changed')
    scope = export['scope']
    trace = package_evidence.trace(ROOT, export, scope['project'], scope['source'],
        scope['manifest_sha256'], export['evidence_hash'])
    grade = evaluation.grade_states(export, ident)
    if grade != result['full_state']:
        raise Blocked('evaluation_saved_complete_state_grade_changed')
    code = case['source']
    if repair:
        labels = json.loads((BASE / 'private-labels.json').read_bytes())['labels']
        label, = [row for row in labels if row['id'] == ident]
        code = label['repair']
    source = 'assessments/' + name + '/contracts/Book.sol'
    if sha256(code.encode()).hexdigest() != binding(source)['sha256']:
        raise Blocked('evaluation_executed_source_differs_from_frozen_source')
    tool, = [row for row in trace['tools'] if row['tool'] == 'forge-package']
    if repair and (grade['status'] != 'verified' or result['counts'] != {'satisfied': 60}):
        raise Blocked('evaluation_executed_repair_failed')
    return {'id': ident, 'repair': repair, 'result': binding(path.relative_to(ROOT).as_posix()),
        'source': binding(source), 'original_export': result['evidence'],
        'complete_state_status': grade['status'], 'typed_assertions': result['counts'],
        'snapshots': grade['state_snapshots'], 'field_comparisons': grade['financial_field_comparisons'],
        'timing': {'preparation_execution_and_grading_wall_seconds': result['wall_seconds'],
            'forge_worker_wall_ms': tool.get('wall_ms'),
            'process_cpu_seconds': None, 'peak_memory_bytes': None,
            'limit': 'Recorded local elapsed times; CPU and peak memory were not measured. Not an isolated engine-speed comparison.'}}


def audit():
    public, _ = evaluation.public()
    private = json.loads((BASE / 'private-labels.json').read_bytes())
    _, response, label_review = reviewed('adv-heldout-source-key-review')
    labels = labels_checked(public, private, response)
    originals = [execution(row['id']) for row in public['cases']]
    repairs = [execution(ident, repair=True) for ident, label in labels.items() if label['source_defect']]
    saved = json.loads((BASE / 'scores.json').read_bytes())
    arms = {}
    for arm in 'ABCDE':
        provenance = None
        if arm == 'B':
            predictions = [{'id': row['id'], 'prediction': 'defect' if row['complete_state_status'] == 'mismatch'
                else 'clean' if row['complete_state_status'] == 'verified' else 'abstain'} for row in originals]
            timing = {'wall_seconds': sum(row['timing']['preparation_execution_and_grading_wall_seconds'] for row in originals),
                'scope': 'Sum of local preparation/execution/grading elapsed times; not directly comparable to remote model latency.'}
        else:
            name = 'adv-heldout-source-arm-' + arm.lower()
            packet, answer, provenance = reviewed(name, accepted=False)
            privacy = public_packet_checked(packet, public, private)
            predictions = answer['results']
            receipt = json.loads((ROOT / provenance['receipt']['path']).read_bytes())
            timing = {'wall_seconds': receipt['elapsed_seconds'], 'returned_usage': receipt['usage'],
                'provider_charge': receipt['provider_charge'], 'scope': 'End-to-end isolated launcher time; provider charge remains unknown.'}
        if len(predictions) != len(labels) or {row['id'] for row in predictions} != set(labels):
            raise Blocked('evaluation_prediction_case_set')
        counts = {'true_positive': 0, 'false_positive': 0, 'true_negative': 0, 'false_negative': 0, 'abstained': 0}
        for row in predictions:
            defect = labels[row['id']]['source_defect']
            prediction = row['prediction']
            if prediction == 'abstain':
                counts['abstained'] += 1
            elif prediction in ('clean', 'defect'):
                correct = (prediction == 'defect') == defect
                counts[('true_' if correct else 'false_') + ('positive' if prediction == 'defect' else 'negative')] += 1
            else:
                raise Blocked('evaluation_invalid_prediction')
        counts['correct'] = counts['true_positive'] + counts['true_negative']
        if any(saved['arms'][arm][key] != value for key, value in counts.items()):
            raise Blocked('evaluation_original_score_disagrees')
        arms[arm] = {**counts, 'timing': timing, 'reviewed_prediction_provenance': provenance,
            'evaluator_packet_check': privacy if arm != 'B' else 'Not an AI evaluator packet.'}
    value = {'schema': 1, 'status': 'independently_reviewed_labels_and_regraded_sources',
        'source': binding('tools/advanced_evaluation_audit.py'),
        'original_frozen': binding('research/advanced-program/evaluation/source-batch4/freeze.json'),
        'original_scores_preserved': binding('research/advanced-program/evaluation/source-batch4/scores.json'),
        'label_review': {'id': 'adv-heldout-source-key-review', **label_review},
        'label_decisions_checked': len(labels), 'arms': arms, 'original_executions': originals,
        'executed_repairs': repairs, 'executed_repair_successes': len(repairs),
        'method_contributions': binding('research/advanced-program/evaluation/source-batch4/method-contributions.json'),
        'retrieval_added_correct': arms['D']['correct'] - arms['C']['correct'],
        'review_added_correct': arms['E']['correct'] - arms['D']['correct'],
        'limits': ['Six sources, one external source author, one shared model family and one observed trial.',
            'Separate local private labels and independent advisory review do not establish organizational custody.',
            'No required-abstention labels; abstention calibration is unmeasured.',
            'Different arms have different supplied context and timing scopes; elapsed times alone do not establish cost effectiveness.',
            'Three complete replacement repairs pass the unchanged finite expectations; no general repair-success rate.']}
    put(BASE / 'adjudicated-evaluation-v4.json', encoded(value))
    return {'arms': {arm: row['correct'] for arm, row in arms.items()},
        'executed_repairs': len(repairs), 'retrieval_added_correct': value['retrieval_added_correct'],
        'review_added_correct': value['review_added_correct'], 'label_decisions_checked': len(labels)}


if __name__ == '__main__':
    print(json.dumps(audit()))
