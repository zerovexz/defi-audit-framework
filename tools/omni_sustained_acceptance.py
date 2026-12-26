"""Approve and observe supplemental backpressure on the unchanged original implementation."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
import assessment
import assessment_workflow
from foundation import Blocked
from phase2 import Queue
import package_preparation
from package_preparation import encoded
from product_acceptance import put

BASE = ROOT / 'research/omni-resumed/sustained'
NAME = 'settlement-sustained'


def prepare():
    original = ROOT / 'assessments/settlement-workflow/contracts/SettlementBook.sol'
    original_raw = original.read_bytes()
    if sha256(original_raw).hexdigest() != 'f97df6b284c350f5dece3864ea8e99fc63432541f1b75b54961f701dc8f31394':
        raise Blocked('original_settlement_source_changed')
    put(ROOT / f'assessments/{NAME}/contracts/SettlementBook.sol', original_raw)
    path = 'tests/labels/settlement_sustained_reference.py'
    raw = (ROOT / path).read_bytes()
    reference = ModuleType('sustained_reference')
    exec(compile(raw, path, 'exec'), reference.__dict__)
    expected = reference.expected()
    recorder = (ROOT / f'assessments/{NAME}/checks/Observe.t.sol').read_text()
    names = re.findall(r'put\("([a-z0-9-]+)"', recorder)
    if names != [name for name, _ in expected]:
        raise Blocked('sustained_recorder_schema_differs_from_reference')
    measurements, checks = {}, []
    for index, (name, value) in enumerate(expected, 1):
        unit = 'status' if any(word in name for word in ('-paid', '-head', '-state', '-accepted', '-completed')) else 'settlement-unit'
        measurements[name] = {'property': f'SUSTAINED-{index:02}', 'unit': unit, 'origin': 'independent_reference'}
        checks.append({'id': name, 'requirement': 'withdrawal-backpressure', 'purpose': 'assessment',
            'assumptions': 'Finite original-source queues, supplied readiness/receiver recovery and enough gas for each committed bounded scan.',
            'limit': 'Local internal units; callbacks return or revert promptly. No general gas, storage or unconditional liveness guarantee.',
            'when': None, 'assert': {'relation': 'equal', 'left': {'fact': name}, 'right': {'value': value, 'unit': unit}}})
    policy = {'schema': 1, 'description': 'Original source sustained FIFO rotation, peer progress, two outages and bounded recovery.',
        'route': 'solidity', 'provenance': 'Separate Python deque/unit reference, frozen before execution; ' + path + ' sha256 ' + sha256(raw).hexdigest(),
        'recording_order': names, 'measurements': measurements, 'checks': checks}
    policy_path = 'specifications/interfaces/' + NAME + '.json'
    put(ROOT / policy_path, encoded(policy))
    recipe = {'schema': 1, 'name': NAME, 'project': NAME, 'alias': 'book',
        'description': 'Supplemental original-source sustained queue measurement.', 'route': 'solidity', 'profile': 'recorded-relations',
        'source': 'assessments/' + NAME, 'source_root': 'contracts',
        'files': {'sources': ['contracts/SettlementBook.sol'], 'tests': ['checks/Observe.t.sol'], 'documentation': []},
        'settings': package_preparation.SETTINGS['solidity'],
        'interface': {'path': policy_path, 'sha256': sha256(encoded(policy)).hexdigest()},
        'unassessed': ['General callback gas, unbounded persistent retry storage and production deployment behavior remain outside this trace.']}
    recipe_path = 'specifications/preparations/' + NAME + '.json'
    put(ROOT / recipe_path, encoded(recipe))
    commitment = {'schema': 1, 'recipe': {'path': recipe_path, 'sha256': sha256(encoded(recipe)).hexdigest()},
        'reference': {'path': path, 'sha256': sha256(raw).hexdigest()}, 'values': expected,
        'source_sha256': sha256(original_raw).hexdigest(), 'source_changed': False, 'frozen_before_runtime': True,
        'recorder_sha256': sha256(recorder.encode()).hexdigest()}
    put(BASE / 'commitment.json', encoded(commitment))
    return commitment


def run():
    commitment = prepare()
    recipe = commitment['recipe']
    preview = package_preparation.prepare(ROOT, recipe['path'], recipe['sha256'])
    if preview['status'] != 'ready_for_review':
        raise Blocked('sustained_package_not_ready')
    prepared = package_preparation.prepare(ROOT, recipe['path'], recipe['sha256'], write=True, preview_pin=preview['preparation_sha256'])
    put(BASE / 'preparation.json', encoded(prepared))
    queue = Queue(ROOT / 'runs/queue.sqlite3')
    with closing(queue.db):
        marker = BASE / 'identity.json'
        if marker.exists():
            identity = json.loads(marker.read_bytes())['id']
        else:
            binding = prepared['workflow']
            identity = assessment_workflow.start(ROOT, queue, binding['path'], binding['sha256'], assessment.attach_scope)
            put(marker, encoded({'id': identity, 'workflow': binding}))
        assessment_workflow.execute(ROOT, queue, identity, assessment.execute, assessment.attach_scope)
        result = assessment_workflow.report(ROOT, queue, identity, lambda job: assessment.report(queue, job))
        for job in {row['job'] for row in result['packages'].values()}:
            assessment.publish_export(ROOT, job, assessment.report(queue, job))
        put(BASE / 'result.json', encoded(result))
    return {'id': identity, 'status_counts': result['analysis']['status_counts'], 'job': result['packages']['book']['job']}


if __name__ == '__main__':
    if sys.argv[1:] == ['prepare']:
        value = prepare()
        print(json.dumps({'reference': value['reference'], 'source_changed': value['source_changed'], 'checks': len(value['values'])}))
    elif sys.argv[1:] == ['--execute-approved']:
        print(json.dumps(run()))
    else:
        raise Blocked('expected_prepare_or_execute_approved')
