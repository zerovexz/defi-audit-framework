"""Freeze otherwise-valid direct-book probes and execute them using the approved package workflow."""
from contextlib import closing
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import assessment
import assessment_workflow
from ethereum_hash import keccak
from foundation import Blocked
from package_preparation import encoded
import package_preparation
from phase2 import Queue
from product_acceptance import put
import package_evidence
from advanced_bridge_guard_evidence import inspect

BASE = ROOT / 'research/advanced-program/bridge/direct-books'
SOURCE = 'assessments/advanced-bridge/contracts/Bridge.sol'
RECORDER = 'assessments/advanced-bridge-guards-corrected/contracts/Recorder.sol'
POLICY = 'specifications/financial/advanced-bridge-direct-books.md'
REFERENCE = 'references/advanced_bridge.py'
METHODS = [('source', 'lock', 0, [0, 0, 17, 0]), ('source', 'deliver', 1, [0]),
           ('source', 'finalize', 2, [0]), ('source', 'activate', 3, [0]), ('source', 'burn', 4, [0]),
           ('source', 'invalidate', 2, [0]), ('source', 'redeem', 5, [0]),
           ('destination', 'deliver', 1, [0, 17]), ('destination', 'invalidate', 2, [0, 17]),
           ('destination', 'activate', 3, [0, 17]), ('destination', 'burn', 4, [0, 17])]
VARIANTS = ('clean', 'source-open', 'destination-open')


def binding(path):
    return {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}


def freeze():
    spec = importlib.util.spec_from_file_location('accepted_bridge_reference', ROOT / REFERENCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # Handwritten stage snapshots, independently compared with the existing reference transition functions.
    stages = [
        [0,0,11,22,2,200,100,100,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0],
        [0,0,11,22,2,200,83,100,17,0,0,0, 1,0,17,1,0,0,0,0, 0,0,0,0,0,0,0,0, 0],
        [0,0,11,22,2,200,83,100,17,17,0,17, 2,0,17,1,0,1,17,0, 0,0,0,0,0,0,0,0, 0],
        [2,0,11,22,2,200,83,100,17,17,0,17, 3,0,17,1,0,1,17,0, 0,0,0,0,0,0,0,0, 0],
        [2,0,11,22,2,200,83,100,17,0,17,17, 4,0,17,1,0,1,0,17, 0,0,0,0,0,0,0,0, 0],
        [2,0,11,22,2,200,83,100,17,0,0,0, 5,0,17,1,0,1,0,0, 0,0,0,0,0,0,0,0, 17]]
    prefixes = [[('lock', [0, 0, 17])], [('deliver', [0, 11, 22, 1])],
                [('advance', [2]), ('finalize', [0, True])], [('activate', [0])], [('burn', [0])]]
    reference = module.Reference()
    if reference.snapshot() != stages[0]:
        raise Blocked('book_guard_initial_reference_disagreement')
    for stage, prefix in enumerate(prefixes, 1):
        for kind, args in prefix:
            if not reference.apply({'kind': kind, 'args': args, 'authorized': True})['accepted']:
                raise Blocked('book_guard_prefix_rejected')
        if reference.snapshot() != stages[stage]:
            raise Blocked('book_guard_handwritten_reference_disagreement')
    probes = []
    for method, (book, name, stage, args) in enumerate(METHODS):
        signature = name + '(' + ','.join(['uint256']*len(args)) + ')'
        data = (keccak(signature.encode())[:4] + b''.join(value.to_bytes(32, 'big') for value in args)).hex()
        for outsider in (False, True):
            probes.append({'index': len(probes)+1, 'method': method, 'book': book, 'name': name,
                           'outsider': outsider, 'prefix_stage': stage, 'input': data, 'before': stages[stage]})
    reason = b'coordinator'
    rejection = keccak(b'Error(string)')[:4] + (32).to_bytes(32, 'big') + len(reason).to_bytes(32, 'big')
    rejection += reason + bytes((-len(reason)) % 32)
    value = {'schema': 1, 'probes': probes, 'coordinator_rejection': rejection.hex(),
             'frozen_before_execution': True, 'handwritten_stages_match_independent_reference': True,
             'inputs': {path: binding(path)['sha256'] for path in (SOURCE, POLICY, REFERENCE)},
             'controls': [{'variant': 'source-open', 'expected_committed': 14, 'mismatching_book': 'source'},
                          {'variant': 'destination-open', 'expected_committed': 8, 'mismatching_book': 'destination'}],
             'original_gate_closed': False}
    put(BASE / 'freeze.json', encoded(value))
    return {'probes': len(probes), 'stage_snapshots': len(stages), 'controls': value['controls']}


def load_frozen():
    value = json.loads((BASE / 'freeze.json').read_bytes())
    for path, pin in value['inputs'].items():
        if binding(path)['sha256'] != pin:
            raise Blocked('book_guard_frozen_input_changed')
    return value


def candidate(variant):
    raw = (ROOT / SOURCE).read_text(encoding='utf-8')
    guard = 'require(msg.sender == coordinator, "coordinator");'
    if variant != 'clean':
        if variant not in VARIANTS or raw.count(guard) != 2:
            raise Blocked('book_guard_variant_anchor')
        position = raw.index(guard) if variant == 'source-open' else raw.rindex(guard)
        raw = raw[:position] + raw[position:].replace(guard, '', 1)
    return raw.encode()


def prepare(variant):
    if variant not in VARIANTS:
        raise Blocked('book_guard_variant')
    frozen = load_frozen()
    put(BASE / 'recorder-provenance.json', encoded({'schema': 1,
        'assignment': 'adv-bridge-direct-book-recorder', 'dispatch_status': 'incomplete',
        'original': binding('assessments/advanced-bridge-guards/contracts/Recorder.sol'),
        'corrected': binding(RECORDER),
        'extraction': binding('research/advanced-program/proposals/adv-bridge-direct-book-recorder-extracted.json'),
        'local_changes': ['Probe/Observation indices changed from0..21 to1..22 for the admitted route.',
                          'Unused Observation auxiliary operands changed to zero; method/caller remain in BookProbe.',
                          'Formatting compressed; fresh outsider per probe and all lifecycle/calldata logic retained.'],
        'independent_authorship_limit': 'Usable engineering source returned by an incomplete dispatch; local integration corrections are separately recorded.'}))
    name = 'adv-bridge-guards-' + variant
    source = 'assessments/' + name
    put(ROOT / source / 'contracts/Bridge.sol', candidate(variant))
    put(ROOT / source / 'contracts/Recorder.sol', (ROOT / RECORDER).read_bytes())
    measurements, checks = {}, []
    for row in frozen['probes']:
        symbol = f'direct-{row["index"]:02}'
        measurements[symbol] = {'property': f'BOOK-{row["index"]:02}', 'unit': 'status', 'origin': 'independent_reference'}
        checks.append({'id': symbol, 'requirement': 'role-policy', 'purpose': 'assessment',
                       'assumptions': 'Two internal-unit books with immutable coordinator and otherwise valid lifecycle input.',
                       'limit': 'Direct-call outcome only; exact calldata, roles and all29 fields are graded separately.',
                       'when': None, 'assert': {'relation': 'equal', 'left': {'fact': symbol}, 'right': {'value': 0, 'unit': 'status'}}})
    interface = {'schema': 1, 'description': 'Direct book caller boundary observations.', 'route': 'solidity',
                 'provenance': 'Frozen direct-book policy and independently checked stage snapshots.',
                 'recording_order': list(measurements), 'measurements': measurements, 'checks': checks}
    ipath = 'specifications/interfaces/' + name + '.json'
    put(ROOT / ipath, encoded(interface))
    recipe = {'schema': 1, 'name': name, 'project': name, 'alias': 'books', 'route': 'solidity', 'profile': 'recorded-relations',
              'description': 'Approved isolated direct-book authorization measurements.', 'source': source, 'source_root': 'contracts',
              'files': {'sources': ['contracts/Bridge.sol'], 'tests': ['contracts/Recorder.sol'], 'documentation': []},
              'settings': package_preparation.SETTINGS['solidity'],
              'interface': {'path': ipath, 'sha256': sha256(encoded(interface)).hexdigest()},
              'unassessed': ['Process durability, arbitrary storage/actors/receipts, real-chain finality and deployed bridges.']}
    path = 'specifications/preparations/' + name + '.json'
    put(ROOT / path, encoded(recipe))
    pin = sha256(encoded(recipe)).hexdigest()
    preview = package_preparation.prepare(ROOT, path, pin)
    if preview['status'] != 'ready_for_review':
        raise Blocked('book_guard_package_preparation ' + json.dumps(preview['issues']))
    prepared = package_preparation.prepare(ROOT, path, pin, write=True, preview_pin=preview['preparation_sha256'])
    put(BASE / name / 'preparation.json', encoded(prepared))
    return name, prepared


def run(variant):
    name, prepared = prepare(variant)
    queue = Queue(ROOT / 'runs/queue.sqlite3')
    with closing(queue.db):
        marker = BASE / name / 'identity.json'
        if marker.exists():
            identity = json.loads(marker.read_bytes())['id']
        else:
            record = prepared['workflow']
            identity = assessment_workflow.start(ROOT, queue, record['path'], record['sha256'], assessment.attach_scope)
            put(marker, encoded({'id': identity, 'workflow': record}))
        assessment_workflow.execute(ROOT, queue, identity, assessment.execute, assessment.attach_scope)
        result = assessment_workflow.report(ROOT, queue, identity, lambda job: assessment.report(queue, job))
        job = result['packages']['books']['job']
        assessment.publish_export(ROOT, job, assessment.report(queue, job))
        put(BASE / name / 'result.json', encoded(result))
    return {'name': name, 'job': job, 'scalar_counts': result['analysis']['status_counts']}


def grade(variant):
    name, _ = prepare(variant)
    result = json.loads((BASE / name / 'result.json').read_bytes())
    job = result['packages']['books']['job']
    report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
    scope = report['scope']
    trace = package_evidence.trace(ROOT, report, scope['project'], scope['source'], scope['manifest_sha256'], report['evidence_hash'])
    tool = next(row for row in trace['tools'] if row['tool'] == 'forge-package')
    graded = inspect(tool, load_frozen())
    graded.update(name=name, job=job, evidence_sha256=report['evidence_hash'], frozen=binding('research/advanced-program/bridge/direct-books/freeze.json'),
                  grader_inputs={path: binding(path)['sha256'] for path in ('src/advanced_bridge_guard_evidence.py',
                      'src/advanced_financial_evidence.py', 'tools/advanced_bridge_guard_assurance.py')})
    put(BASE / name / 'full-state-grade.json', encoded(graded))
    return {key: graded[key] for key in ('name', 'job', 'status', 'probes', 'state_snapshots',
                                        'financial_field_comparisons', 'committed_direct_calls')}


if __name__ == '__main__':
    if sys.argv[1:] == ['freeze']:
        result = freeze()
    elif len(sys.argv) == 3 and sys.argv[1] in ('--execute-approved', 'grade'):
        result = run(sys.argv[2]) if sys.argv[1] == '--execute-approved' else grade(sys.argv[2])
    else:
        raise Blocked('expected_book_guard_action')
    print(json.dumps(result))
