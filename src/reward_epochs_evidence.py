"""Grade epoch reward measurements against the separately pinned Fraction ledger."""
from hashlib import sha256
from fractions import Fraction
import json
from types import ModuleType

from foundation import Blocked, bounded_read, local_path
import package_evidence
import relations


PROJECT = 'reward-epochs'
SOURCE = 'assessments/' + PROJECT
REQUIREMENT = 'reward-schedule-change'
MANIFEST = '036474335671a892de64538cdd3d180971ea4bdce231dfe77706b4d356693987'
LABEL = 'tests/labels/reward_epochs_reference.py'
LABEL_SHA256 = '1674480dee986e928ab60acde16bb37e1bd35b987220510c30b30bb491b25f94'
RUNS = {
    '513998f91ccf4510b2a21e61ebfb81dc': 'fd86ab199bb00602850dbde1ca395917204199b7e470248b01cda17f172b4010',
    '4407a532a8f5470fbd1c035e42b00b5e': '25328578ff20bfddd38603074801612c9e16d5a881c4af7af20a89f073f400be',
}
LIMITATIONS = ('Two participants, internal funded units, weights totaling at most 100, floor to A and remainder to B. '
               'One fixed three-allocation sequence; no token transfers, elapsed-time accrual or live environment. '
               'External peer source review was rejected for a token overrun; independent local reference grading completed.')


def grade(root, report, digest):
    evidence = package_evidence.trace(root, report, PROJECT, SOURCE, MANIFEST, digest)
    source = bounded_read(local_path(root, LABEL), 16384)
    if sha256(source).hexdigest() != LABEL_SHA256:
        raise Blocked('reward_label_pin_mismatch')
    reference = ModuleType('reward_epochs_reference')
    exec(compile(source, LABEL, 'exec'), reference.__dict__)
    labels = reference.labels()
    samples = evidence['samples']
    if len(samples) != len(labels):
        raise Blocked('reward_measurement_count_mismatch')
    comparisons = relations.compare(samples, evidence['specification'])
    repriced = Fraction(101 * 3, 3 + 1)
    first = repriced.numerator // repriced.denominator
    opposed = {'opposed-a': first, 'opposed-b': 101 - first}
    checks, failures, controls = [], [], []
    for index, ((name, expected, kind), row, comparison) in enumerate(zip(labels, samples, comparisons), 1):
        if row[2:] != [expected, 0, 0]:
            raise Blocked('reward_recorder_operand_mismatch')
        accepted = kind == 'accepted'
        correct = row[1] == expected if accepted else row[1] != expected and row[1] == opposed[name]
        item = {'row': index, 'check': name, 'origin': kind, 'expected': expected,
                'observed': row[1], 'correct': correct}
        if not correct:
            failures.append(item)
        if accepted and correct:
            checks.append(name)
        if not accepted:
            item['expected_opposed_observation'] = opposed[name]
            controls.append(item)
        if comparison['verdict'] != ('match' if accepted else 'mismatch'):
            item['relation_disagrees'] = True
    return {'status': 'verified' if not failures else 'mismatch', 'job': report['id'], 'sha256': digest,
            'manifest_sha256': MANIFEST, 'input_sha256': evidence['input_sha256'], 'requirement': REQUIREMENT,
            'accepted_measurements': [len(checks), 56], 'source_defect_controls': controls,
            'matched_source_defect_controls': [sum(row['correct'] for row in controls), 2],
            'checks': checks, 'failures': failures, 'limitations': LIMITATIONS}


def published(root, read_job):
    results = []
    traces = []
    for job, pin in RUNS.items():
        report = read_job(job)
        if report['id'] != job:
            raise Blocked('reward_job_pin_mismatch')
        result = grade(root, report, pin)
        if result['status'] != 'verified':
            raise Blocked('reward_frozen_reference_disagrees')
        results.append(result)
        traces.append(report['artifact']['observation']['tools'][2]['observations'])
        exported = json.loads(bounded_read(local_path(root, f'runs/exports/{job}.json'), 4 << 20))
        if any(json.dumps(exported[key], sort_keys=True) != json.dumps(report[key], sort_keys=True)
               for key in ('id', 'status', 'evidence_hash', 'scope', 'artifact')):
            raise Blocked('reward_export_mismatch')
    if traces[0] != traces[1] or results[0]['input_sha256'] != results[1]['input_sha256']:
        raise Blocked('reward_repeat_mismatch')
    return dict(results[0], repeat={key: results[1][key] for key in ('job', 'sha256')})
