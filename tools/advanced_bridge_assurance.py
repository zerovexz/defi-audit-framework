"""Freeze independently authored bridge expectations, then prepare and execute isolated packages."""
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
from advanced_bridge_evidence import inspect

BASE = ROOT / 'research/advanced-program/bridge'
REFERENCE = 'references/advanced_bridge.py'
POLICY = 'specifications/financial/advanced-bridge-recovery.md'
SOURCE = 'assessments/advanced-bridge/contracts/Bridge.sol'
SIGNATURES = {'lock': 'lock(uint256,uint256,uint256)', 'deliver': 'deliver(uint256,uint256,uint256,uint256)',
              'advance': 'advance(uint256)', 'finalize': 'finalize(uint256,bool)', 'invalidate': 'invalidate(uint256)',
              'resume': 'resume()', 'activate': 'activate(uint256)', 'burn': 'burn(uint256)', 'redeem': 'redeem(uint256)'}
VARIANTS = ('clean', 'quarantine', 'early', 'seen', 'unburned')


def binding(path):
    return {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}


def load_frozen():
    result = json.loads((BASE / 'freeze.json').read_bytes())
    for key in ('reference', 'policy'):
        if binding(result[key]['path']) != result[key]:
            raise Blocked('bridge_frozen_input_changed')
    return result


def freeze():
    spec = importlib.util.spec_from_file_location('independent_bridge_reference', ROOT / REFERENCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.build_reference()
    for scenario in result['scenarios']:
        reference = module.Reference()
        if reference.snapshot() != scenario['initial']:
            raise Blocked('bridge_initial_fixture_disagreement')
        observed = reference.replay([row['input'] for row in scenario['actions']])
        if encoded(observed) != encoded(scenario['actions']):
            raise Blocked('bridge_handwritten_fixture_disagreement ' + scenario['id'])
    scenarios = [row['id'] for row in result['scenarios']]
    controls = [{'variant': variant, 'scenario': scenario,
                 'expected': 'mismatch' if (variant, index) in {('quarantine', 0), ('early', 1),
                     ('seen', 0), ('seen', 1), ('unburned', 1)} else 'verified'}
                for variant in VARIANTS[1:] for index, scenario in enumerate(scenarios)]
    result.update(reference=binding(REFERENCE), policy=binding(POLICY), frozen_before_candidate_execution=True,
                  handwritten_snapshots_match_independent_replay=True, control_applicability=controls,
                  limits=['Two local books and trusted coordinator decisions; elapsed age does not establish finality.',
                          'Rollback is limited to unfinalized receipts; postfinal reorganizations remain outside the assumption.',
                          'Conditional finalize/activate bound is two calls after all stated preconditions, not network liveness.'])
    put(BASE / 'freeze.json', encoded(result))
    return {'scenarios': len(scenarios), 'actions': sum(len(row['actions']) for row in result['scenarios']),
            'reference_sha256': result['reference']['sha256'], 'control_pairings': len(controls)}


def calldata(operation):
    return keccak(SIGNATURES[operation['kind']].encode())[:4] + b''.join(int(value).to_bytes(32, 'big') for value in operation['args'])


RECORDER = '''// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./Bridge.sol";
contract RejectedActor {
    function forward(address target,bytes calldata data) external returns(bool,bytes memory) { return target.call(data); }
}
contract Recorder {
    event Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d);
    event BridgeState(uint256 step,bool afterOperation,uint256[] values);
    event FinancialAction(uint256 step,address actor,bytes input,bool committed,bytes returned);
    Bridge private bridge;
    RejectedActor private outsider;
    mapping(uint256=>bool) private accepted;
    function action(uint256 step,bytes memory input,bool authorized) private {
        emit BridgeState(step,false,bridge.snapshot());
        bool ok; bytes memory returned;
        if(authorized) (ok,returned)=address(bridge).call(input);
        else (ok,returned)=outsider.forward(address(bridge),input);
        accepted[step]=ok;
        emit FinancialAction(step,authorized?address(this):address(outsider),input,ok,returned);
        emit BridgeState(step,true,bridge.snapshot());
    }
    function test_RecordObservations() public {
        bridge=new Bridge(); outsider=new RejectedActor();
ACTIONS
OBSERVATIONS
    }
}
'''


def candidate(variant):
    raw = (ROOT / SOURCE).read_text(encoding='utf-8')
    if variant == 'quarantine':
        old, new = 'if (r.status == 2) destination.invalidate(id, r.amount);', '// Educational opposed control: tentative quarantine is left behind.'
    elif variant == 'early':
        old, new = 'tick >= r.lockTick + FINALITY_DELAY', 'tick >= r.lockTick + FINALITY_DELAY - 1'
    elif variant == 'seen':
        old, new = 'function slot(uint256 id)', 'function resetSeen() external onlyCoordinator { for(uint256 i;i<2;i++) slots[i].seen=false; }\n    function slot(uint256 id)'
        if raw.count(old) != 1:
            raise Blocked('bridge_seen_control_anchor')
        raw = raw.replace(old, new)
        old, new = 'paused = false;', 'destination.resetSeen();\n        paused = false;'
    elif variant == 'unburned':
        old, new = 'require(r.status == 5, "status");', 'require(r.status == 5 || r.status == 4, "status");'
    elif variant == 'clean':
        return raw.encode()
    else:
        raise Blocked('bridge_variant')
    if raw.count(old) != 1:
        raise Blocked('bridge_control_anchor')
    return raw.replace(old, new).encode()


def prepare(variant, scenario_id):
    if variant not in VARIANTS:
        raise Blocked('bridge_variant')
    frozen = load_frozen()
    scenario = next(row for row in frozen['scenarios'] if row['id'] == scenario_id)
    alias = 'rollback' if scenario_id == 'tentative-rollback-recovery' else 'finality'
    name = f'adv-bridge-{alias}-{variant}'
    source = f'assessments/{name}'
    put(ROOT / source / 'contracts/Bridge.sol', candidate(variant))
    calls = [f'        action({step},hex"{calldata(row["input"]).hex()}",{str(row["input"]["authorized"]).lower()});'
             for step, row in enumerate(scenario['actions'], 1)]
    observations = [f'        emit Observation({step},accepted[{step}]?1:0,0,0,0);' for step in range(1, len(calls) + 1)]
    recorder = RECORDER.replace('ACTIONS', '\n'.join(calls)).replace('OBSERVATIONS', '\n'.join(observations))
    put(ROOT / source / 'contracts/Recorder.sol', recorder.encode())
    measurements, checks = {}, []
    for step, row in enumerate(scenario['actions'], 1):
        symbol = f'accepted-{step:02}'
        measurements[symbol] = {'property': f'BRIDGE-{step:02}', 'unit': 'status', 'origin': 'independent_reference'}
        checks.append({'id': symbol, 'requirement': 'bridge-finality-rollback', 'purpose': 'assessment',
            'assumptions': 'Trusted virtual clock and canonical decisions; two same-VM books and fixed internal units.',
            'limit': 'Only frozen educational transitions; full accounting state and identities are graded separately.',
            'when': None, 'assert': {'relation': 'equal', 'left': {'fact': symbol},
                                   'right': {'value': int(row['accepted']), 'unit': 'status'}}})
    interface = {'schema': 1, 'description': 'Tentative bridge lifecycle acceptance observations.', 'route': 'solidity',
                 'provenance': 'Independent handwritten bridge reference ' + frozen['reference']['sha256'],
                 'recording_order': list(measurements), 'measurements': measurements, 'checks': checks}
    interface_path = 'specifications/interfaces/' + name + '.json'
    put(ROOT / interface_path, encoded(interface))
    recipe = {'schema': 1, 'name': name, 'project': name, 'alias': 'pool', 'route': 'solidity',
              'profile': 'recorded-relations', 'description': 'Approved isolated two-book educational bridge.',
              'source': source, 'source_root': 'contracts',
              'files': {'sources': ['contracts/Bridge.sol'], 'tests': ['contracts/Recorder.sol'], 'documentation': []},
              'settings': package_preparation.SETTINGS['solidity'],
              'interface': {'path': interface_path, 'sha256': sha256(encoded(interface)).hexdigest()},
              'unassessed': ['Real chains, proof authentication, external assets, network liveness, durable process state and postfinal reorganization.']}
    path = 'specifications/preparations/' + name + '.json'
    put(ROOT / path, encoded(recipe))
    pin = sha256(encoded(recipe)).hexdigest()
    preview = package_preparation.prepare(ROOT, path, pin)
    if preview['status'] != 'ready_for_review':
        raise Blocked('bridge_package_preparation ' + json.dumps(preview['issues']))
    prepared = package_preparation.prepare(ROOT, path, pin, write=True, preview_pin=preview['preparation_sha256'])
    put(BASE / name / 'preparation.json', encoded(prepared))
    return name, scenario, prepared


def run(variant, scenario_id):
    name, scenario, prepared = prepare(variant, scenario_id)
    queue = Queue(ROOT / 'runs/queue.sqlite3')
    with closing(queue.db):
        marker = BASE / name / 'identity.json'
        if marker.exists():
            identity = json.loads(marker.read_bytes())['id']
        else:
            binding = prepared['workflow']
            identity = assessment_workflow.start(ROOT, queue, binding['path'], binding['sha256'], assessment.attach_scope)
            put(marker, encoded({'id': identity, 'workflow': binding}))
        assessment_workflow.execute(ROOT, queue, identity, assessment.execute, assessment.attach_scope)
        result = assessment_workflow.report(ROOT, queue, identity, lambda job: assessment.report(queue, job))
        job = result['packages']['pool']['job']
        report = assessment.report(queue, job)
        assessment.publish_export(ROOT, job, report)
        put(BASE / name / 'result.json', encoded(result))
    return {'name': name, 'job': job, 'scalar_counts': result['analysis']['status_counts']}


def grade(variant, scenario_id):
    name, scenario, prepared = prepare(variant, scenario_id)
    workflow = json.loads((BASE / name / 'result.json').read_bytes())
    job = workflow['packages']['pool']['job']
    report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
    scope = report['scope']
    trace = package_evidence.trace(ROOT, report, scope['project'], scope['source'], scope['manifest_sha256'], report['evidence_hash'])
    tool = next(row for row in trace['tools'] if row['tool'] == 'forge-package')
    graded = inspect(tool, scenario, [calldata(row['input']).hex() for row in scenario['actions']])
    graded.update(name=name, job=job, evidence_sha256=report['evidence_hash'], frozen=binding('research/advanced-program/bridge/freeze.json'),
                  grader_inputs={path: binding(path)['sha256'] for path in ('src/advanced_bridge_evidence.py',
                      'src/advanced_financial_evidence.py', 'src/sequence_properties.py', 'tools/advanced_bridge_assurance.py')})
    put(BASE / name / 'full-state-grade.json', encoded(graded))
    return {key: graded[key] for key in ('name', 'job', 'status', 'transitions', 'state_snapshots')} | {
        'differences': len(graded['differences']), 'generic_sequence': graded['sequence_properties']['status']}


if __name__ == '__main__':
    if sys.argv[1:] == ['freeze']:
        result = freeze()
    elif len(sys.argv) == 4 and sys.argv[1] in ('prepare', '--execute-approved', 'grade'):
        action, variant, scenario_id = sys.argv[1:]
        result = (run(variant, scenario_id) if action == '--execute-approved' else
                  grade(variant, scenario_id) if action == 'grade' else {'name': prepare(variant, scenario_id)[0]})
    else:
        raise Blocked('expected_bridge_action')
    print(json.dumps(result))
