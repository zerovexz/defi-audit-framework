"""Versioned exit-credit and allowance observations; original stable jobs stay immutable."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import assessment
import assessment_workflow
import advanced_stable_assurance as original
import package_evidence
import package_preparation
from package_preparation import encoded
from phase2 import Queue
from product_acceptance import put
from foundation import Blocked
import stable_entitlement_evidence as evidence

BASE = ROOT / 'research/advanced-program/stableswap/entitlements'
VARIANTS = ('clean', 'exit-history', 'allowance-open')
SELF = 'tools/advanced_stable_entitlements.py'


def binding(path):
    return {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}


def freeze():
    old = original.load_frozen()
    spec = importlib.util.spec_from_file_location('entitlement_reference', ROOT / original.REFERENCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    reference = module.Reference()
    rows = [{'step': 0, 'phase': 0, 'values': sum(reference.s['allowance'], [])}]
    for step, row in enumerate(old['actions'], 1):
        rows.append({'step': step, 'phase': 0, 'values': sum(reference.s['allowance'], [])})
        reference.apply(row['input'])
        rows.append({'step': step, 'phase': 1, 'values': sum(reference.s['allowance'], [])})
    financial, _ = reference.measure()
    reference.s['allowance'][0][1] = 0
    prior = deepcopy(reference.s)
    probe = reference.apply({'kind': 'join', 'actor': 'A', 'args': {'amountX': 17, 'amountY': 1, 'minShares': 0}})
    if probe['accepted'] or reference.s != prior or probe['before'] != financial:
        raise Blocked('allowance_reference_rollback')
    frozen = {'schema': 1, 'original': binding('research/advanced-program/stableswap/freeze.json'),
        'reference': binding(original.REFERENCE), 'allowances': rows,
        'probe': {'financial': financial, 'allowances': sum(prior['allowance'], []),
                  'input': original.calldata(probe['input']).hex(), 'accepted': False,
                  'rejection': 'Error("allowance")'},
        'controls': [{'variant': 'exit-history', 'financial': 'mismatch', 'allowances': 'verified'},
                     {'variant': 'allowance-open', 'financial': 'verified', 'allowances': 'mismatch'}],
        'frozen_before_execution': True,
        'limits': ['Existing independent reference reused; new allowance projection/recorder/grader authored locally.',
                   'No general asset behavior, production Curve equivalence or original gate closure.']}
    put(BASE / 'freeze.json', encoded(frozen))
    return {'allowance_snapshots': len(rows), 'allowance_values': len(rows) * 6, 'rollback_probes': 1}


def load_frozen():
    row = json.loads((BASE / 'freeze.json').read_bytes())
    for key in ('original', 'reference'):
        if binding(row[key]['path']) != row[key]:
            raise Blocked('entitlement_frozen_changed')
    return row


def prepare(variant):
    if variant not in VARIANTS:
        raise Blocked('entitlement_variant')
    frozen = load_frozen()
    old = original.load_frozen()
    name = 'adv-stable-ent-' + variant
    source = 'assessments/' + name
    pool = original.candidate('clean').decode()
    asset = (ROOT / original.ASSET).read_text(encoding='utf-8')
    if variant == 'exit-history':
        anchor = 'shares[who]-=amount;supply-=amount;'
        assert pool.count(anchor) == 1
        pool = pool.replace(anchor, anchor + '\n        for(uint256 i;i<2;i++){credits[0][i]=fees[i]*shares[0]/supply;credits[1][i]=fees[i]-credits[0][i];}')
    elif variant == 'allowance-open':
        anchor = 'allowance[from][msg.sender]=remaining-value;'
        assert asset.count(anchor) == 1
        asset = asset.replace(anchor, 'allowance[from][msg.sender]=remaining;')
    recorder = original.RECORDER.replace('contract Recorder {', '''contract Recorder {
    address[3] private actors; Asset[2] private tokens;
    event StableAllowances(uint256 step,bool afterOperation,uint256[] values);
    event AllowanceRollback(uint256[] beforeFinancial,uint256[] afterFinancial,
        uint256[] beforeAllowances,uint256[] afterAllowances,bool committed,bytes returned);
    function allowances() private view returns(uint256[] memory values) {
        values=new uint256[](6);
        for(uint256 i;i<3;i++)for(uint256 j;j<2;j++)values[2*i+j]=tokens[j].allowance(actors[i],address(pool));
    }
''').replace('function approve(Asset asset,address pool) external',
            'function setAllowance(Asset asset,address pool,uint256 amount) external { asset.approve(pool,amount); }\n    function approve(Asset asset,address pool) external')
    recorder = recorder.replace('emit StableState(step,afterOperation,values);',
        'emit StableState(step,afterOperation,values);\n        emit StableAllowances(step,afterOperation,allowances());')
    recorder = recorder.replace('capture(0,false);',
        'actors=[address(a),address(b),address(t)];tokens=[x,y];\n        capture(0,false);')
    calls = [f'        action({step},{row["input"]["actor"].lower()},hex"{original.calldata(row["input"]).hex()}");'
             for step, row in enumerate(old['actions'], 1)]
    probe = '''
        a.setAllowance(y,address(pool),0);
        uint256[] memory bf=pool.snapshot();uint256[] memory ba=allowances();
        (bool committed,bytes memory returned)=a.invoke(address(pool),hex"PAYLOAD");
        emit AllowanceRollback(bf,pool.snapshot(),ba,allowances(),committed,returned);
        emit Observation(1,committed?1:0,0,0,0);
'''.replace('PAYLOAD', frozen['probe']['input'])
    recorder = recorder.replace('ACTIONS', '\n'.join(calls)).replace('OBSERVATIONS', probe)
    for file, text in (('StablePool.sol', pool), ('Asset.sol', asset), ('Recorder.sol', recorder)):
        put(ROOT / source / 'contracts' / file, text.encode())
    interface = {'schema': 1, 'route': 'solidity', 'description': 'Independent failed-pull policy projection.',
        'provenance': 'Frozen allowance rollback reference, complete financial and allowance grading is separate.',
        'recording_order': ['committed'], 'measurements': {'committed': {'property': 'ENT-ROLLBACK', 'unit': 'status', 'origin': 'independent_reference'}},
        'checks': [{'id': 'rollback-rejected', 'requirement': 'composition-accounting', 'purpose': 'assessment',
            'assumptions': 'Ordinary token allowance fails on the second pull.',
            'limit': 'Finite owned token fixture.', 'when': None,
            'assert': {'relation': 'equal', 'left': {'fact': 'committed'}, 'right': {'value': 0, 'unit': 'status'}}}]}
    ipath = 'specifications/interfaces/' + name + '.json'
    put(ROOT / ipath, encoded(interface))
    recipe = {'schema': 1, 'name': name, 'project': name, 'alias': 'pool', 'route': 'solidity',
        'profile': 'recorded-relations', 'description': 'Stable exit entitlement and explicit allowance observations.',
        'source': source, 'source_root': 'contracts',
        'files': {'sources': ['contracts/StablePool.sol', 'contracts/Asset.sol'], 'tests': ['contracts/Recorder.sol'], 'documentation': []},
        'settings': package_preparation.SETTINGS['solidity'], 'interface': {'path': ipath, 'sha256': sha256(encoded(interface)).hexdigest()},
        'unassessed': frozen['limits']}
    path = 'specifications/preparations/' + name + '.json'
    put(ROOT / path, encoded(recipe))
    pin = sha256(encoded(recipe)).hexdigest()
    preview = package_preparation.prepare(ROOT, path, pin)
    if preview['status'] != 'ready_for_review':
        raise Blocked('entitlement_preparation ' + json.dumps(preview['issues']))
    prepared = package_preparation.prepare(ROOT, path, pin, write=True, preview_pin=preview['preparation_sha256'])
    put(BASE / name / 'preparation.json', encoded(prepared))
    return name, old, prepared


def run(variant):
    name, _, prepared = prepare(variant)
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
    return grade(variant)


def grade(variant):
    name, old, _ = prepare(variant)
    result = json.loads((BASE / name / 'result.json').read_bytes())
    job = result['packages']['pool']['job']
    report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
    scope = report['scope']
    trace = package_evidence.trace(ROOT, report, scope['project'], scope['source'], scope['manifest_sha256'], report['evidence_hash'])
    tool = next(row for row in trace['tools'] if row['tool'] == 'forge-package')
    value = evidence.inspect(tool, old, load_frozen(), [original.calldata(row['input']).hex() for row in old['actions']])
    value.update(job=job, name=name, frozen=binding('research/advanced-program/stableswap/entitlements/freeze.json'),
                 evidence_sha256=report['evidence_hash'], grader=binding('src/stable_entitlement_evidence.py'))
    put(BASE / name / 'grade.json', encoded(value))
    return {key: value[key] for key in ('job', 'name', 'status', 'financial_status', 'allowance_status', 'rollback_status', 'allowance_comparisons')}


if __name__ == '__main__':
    if sys.argv[1:] == ['freeze']:
        value = freeze()
    else:
        value = {'--execute-approved': run, 'grade': grade}[sys.argv[1]](sys.argv[2])
    print(json.dumps(value))
