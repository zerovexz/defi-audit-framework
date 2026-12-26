"""Freeze and execute exact stable-pool liquidity transitions through existing isolated workflows."""
from contextlib import closing
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from ethereum_hash import keccak
import assessment
import assessment_workflow
import package_preparation
from package_preparation import encoded
from product_acceptance import put
from phase2 import Queue
import package_evidence
import advanced_stableswap_evidence as evidence

BASE = ROOT / 'research/advanced-program/stableswap'
POLICY = 'specifications/financial/advanced-stableswap-shocks.md'
REFERENCE = 'references/advanced_stableswap.py'
SOURCE = 'assessments/advanced-stableswap/contracts/StablePool.sol'
ASSET = 'assessments/advanced-concentrated-corrected/contracts/Asset.sol'
SIGNATURES = {'bootstrap': ('bootstrap()', ()), 'join': ('join(uint256,uint256,uint256)', ('amountX', 'amountY', 'minShares')),
    'swap': ('swap(uint256,uint256,uint256)', ('inputAsset', 'grossInput', 'minOutput')),
    'exit': ('exit(uint256,uint256,uint256)', ('shares', 'minX', 'minY')),
    'claim': ('claim(uint256,uint256)', ('asset', 'amount'))}
VARIANTS = ('clean', 'amplification', 'mint-up', 'output-down', 'gross-reserve', 'history')


def binding(path):
    return {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}


def freeze():
    spec = importlib.util.spec_from_file_location('independent_stable_reference', ROOT / REFERENCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    frozen = module.build_reference()
    if len(frozen['actions']) != 19 or len(frozen['expected']) != 57:
        raise Blocked('stable_reference_portfolio_shape')
    module.Reference().replay(frozen['actions'], verify=True)
    frozen.update(reference=binding(REFERENCE), policy=binding(POLICY), frozen_before_candidate_execution=True,
        source_authorship='Local implementation after failed independent engineering dispatch; separate independent reference author received policy only.',
        controls=[{'variant': name, 'expected': 'mismatch'} for name in VARIANTS[1:]])
    frozen['certificate_validation'] = evidence.certificates(frozen)
    put(BASE / 'freeze.json', encoded(frozen))
    return {'actions': 19, 'sampled_expectations': 57, **frozen['certificate_validation']}


def load_frozen():
    value = json.loads((BASE / 'freeze.json').read_bytes())
    for key in ('reference', 'policy'):
        if binding(value[key]['path']) != value[key]:
            raise Blocked('stable_frozen_input_changed')
    return value


def calldata(request):
    signature, names = SIGNATURES[request['kind']]
    return keccak(signature.encode())[:4]+b''.join(request['args'][name].to_bytes(32, 'big') for name in names)


RECORDER = '''// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./StablePool.sol";
contract StableActor {
    function approve(Asset asset,address pool) external { asset.approve(pool,1000000000); }
    function invoke(address target,bytes calldata data) external returns(bool,bytes memory) { return target.call(data); }
}
contract Recorder {
    event Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d);
    event StableState(uint256 step,bool afterOperation,uint256[] values);
    event FinancialAction(uint256 step,address actor,bytes input,bool committed,bytes returned);
    StablePool private pool;
    mapping(uint256=>uint256[]) private recorded;
    function capture(uint256 step,bool afterOperation) private {
        uint256[] memory values=pool.snapshot();
        emit StableState(step,afterOperation,values);
        if(afterOperation)recorded[step]=values;
    }
    function action(uint256 step,StableActor actor,bytes memory input) private {
        capture(step,false);
        (bool ok,bytes memory returned)=actor.invoke(address(pool),input);
        emit FinancialAction(step,address(actor),input,ok,returned);
        capture(step,true);
    }
    function test_RecordObservations() public {
        StableActor a=new StableActor();StableActor b=new StableActor();StableActor t=new StableActor();
        Asset x=new Asset(address(a),address(b),address(t));Asset y=new Asset(address(a),address(b),address(t));
        pool=new StablePool(address(x),address(y),address(a),address(b),address(t));
        a.approve(x,address(pool));a.approve(y,address(pool));b.approve(x,address(pool));b.approve(y,address(pool));
        t.approve(x,address(pool));t.approve(y,address(pool));
        capture(0,false);
ACTIONS
OBSERVATIONS
    }
}
'''


def candidate(variant):
    source = (ROOT / SOURCE).read_text(encoding='utf-8')
    edits = {'amplification': ('uint256 private constant ANN = 200;', 'uint256 private constant ANN = 100;'),
        'mint-up': ('supply*(d1-d0)/d0', '(supply*(d1-d0)+d0-1)/d0'),
        'output-down': ('return lo;\n    }\n    function pull', 'return lo-1;\n    }\n    function pull'),
        'gross-reserve': ('reserves[inputAsset]+=net;', 'reserves[inputAsset]+=grossInput;'),
        'history': ('supply+=minted;shares[who]+=minted;',
            'supply+=minted;shares[who]+=minted;\n        for(uint256 i;i<2;i++){credits[0][i]=fees[i]*shares[0]/supply;credits[1][i]=fees[i]-credits[0][i];}')}
    if variant != 'clean':
        old, new = edits[variant]
        if source.count(old) != 1:
            raise Blocked('stable_control_anchor')
        source = source.replace(old, new)
    return source.encode()


def prepare(variant):
    if variant not in VARIANTS:
        raise Blocked('stable_variant')
    frozen = load_frozen()
    name = 'adv-stable-' + variant
    source = 'assessments/' + name
    put(ROOT / source / 'contracts/StablePool.sol', candidate(variant))
    put(ROOT / source / 'contracts/Asset.sol', (ROOT / ASSET).read_bytes())
    calls = [f'        action({step},{row["input"]["actor"].lower()},hex"{calldata(row["input"]).hex()}");'
             for step, row in enumerate(frozen['actions'], 1)]
    observations, measurements, checks = [], {}, []
    for index, row in enumerate(frozen['expected'], 1):
        match = re.fullmatch(r'action_(\d+)\.after\[(\d+)\]', row['symbol'])
        step, field = int(match[1])+1, int(match[2])
        observations.append(f'        emit Observation({index},recorded[{step}][{field}],0,0,0);')
        symbol = f'measurement-{index:02}'
        unit = 'invariant-unit' if field == 2 else 'share-unit' if field == 3 else 'asset-y' if field in (11, 13, 15, 17, 19, 21) else 'asset-x'
        measurements[symbol] = {'property': f'STABLE-{index:02}', 'unit': unit, 'origin': 'independent_reference'}
        checks.append({'id': symbol, 'requirement': 'stableswap-liquidity-shock', 'purpose': 'assessment',
            'assumptions': 'Two ordinary assets, positive reserves, A100/Ann200 and exact independently bracketed roots.',
            'limit': 'Finite educational liquidity transitions; full23-field/action grading is separate.',
            'when': None, 'assert': {'relation': 'equal', 'left': {'fact': symbol}, 'right': {'value': row['expected'], 'unit': unit}}})
    recorder = RECORDER.replace('ACTIONS', '\n'.join(calls)).replace('OBSERVATIONS', '\n'.join(observations))
    put(ROOT / source / 'contracts/Recorder.sol', recorder.encode())
    interface = {'schema': 1, 'description': 'Stable-pool liquidity shock projections.', 'route': 'solidity',
                 'provenance': 'Independent exact reference ' + frozen['reference']['sha256'],
                 'recording_order': list(measurements), 'measurements': measurements, 'checks': checks}
    ipath = 'specifications/interfaces/' + name + '.json'
    put(ROOT / ipath, encoded(interface))
    recipe = {'schema': 1, 'name': name, 'project': name, 'alias': 'pool', 'route': 'solidity',
        'profile': 'recorded-relations', 'description': 'Approved educational stable-pool liquidity transitions.',
        'source': source, 'source_root': 'contracts',
        'files': {'sources': ['contracts/StablePool.sol', 'contracts/Asset.sol'], 'tests': ['contracts/Recorder.sol'], 'documentation': []},
        'settings': package_preparation.SETTINGS['solidity'], 'interface': {'path': ipath, 'sha256': sha256(encoded(interface)).hexdigest()},
        'unassessed': ['Production Curve, arbitrary amplification/rates/assets, full closure, live prices and economic robustness.']}
    path = 'specifications/preparations/' + name + '.json'
    put(ROOT / path, encoded(recipe))
    pin = sha256(encoded(recipe)).hexdigest()
    preview = package_preparation.prepare(ROOT, path, pin)
    if preview['status'] != 'ready_for_review':
        raise Blocked('stable_preparation ' + json.dumps(preview['issues']))
    prepared = package_preparation.prepare(ROOT, path, pin, write=True, preview_pin=preview['preparation_sha256'])
    put(BASE / name / 'preparation.json', encoded(prepared))
    return name, frozen, prepared


def run(variant):
    name, frozen, prepared = prepare(variant)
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
        job = result['packages']['pool']['job']
        assessment.publish_export(ROOT, job, assessment.report(queue, job))
        put(BASE / name / 'result.json', encoded(result))
    return {'name': name, 'job': job, 'scalar_counts': result['analysis']['status_counts']}


def grade(variant):
    name, frozen, prepared = prepare(variant)
    result = json.loads((BASE / name / 'result.json').read_bytes())
    job = result['packages']['pool']['job']
    report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
    scope = report['scope']
    trace = package_evidence.trace(ROOT, report, scope['project'], scope['source'], scope['manifest_sha256'], report['evidence_hash'])
    forge = next(row for row in trace['tools'] if row['tool'] == 'forge-package')
    graded = evidence.inspect(forge, frozen, [calldata(row['input']).hex() for row in frozen['actions']])
    graded.update(name=name, job=job, evidence_sha256=report['evidence_hash'], frozen=binding('research/advanced-program/stableswap/freeze.json'),
        grader_inputs={path: binding(path)['sha256'] for path in ('src/advanced_stableswap_evidence.py',
            'src/advanced_financial_evidence.py', 'src/sequence_properties.py', 'tools/advanced_stable_assurance.py')})
    put(BASE / name / 'full-state-grade.json', encoded(graded))
    return {key: graded[key] for key in ('name', 'job', 'status', 'transitions', 'state_snapshots', 'root_certificates')} | {
        'differences': len(graded['differences']), 'generic_sequence': graded['sequence_properties']['status']}


if __name__ == '__main__':
    if sys.argv[1:] == ['freeze']:
        result = freeze()
    elif len(sys.argv) == 3 and sys.argv[1] in ('--execute-approved', 'grade'):
        result = run(sys.argv[2]) if sys.argv[1] == '--execute-approved' else grade(sys.argv[2])
    else:
        raise Blocked('expected_stable_action')
    print(json.dumps(result))
