"""Reuse the approved package/workflow route for weighted liquidity and fee observations."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'),str(ROOT / 'src')]
import assessment
import assessment_workflow
from foundation import Blocked
from phase2 import Queue
import package_preparation
from package_preparation import encoded
from product_acceptance import put

BASE = ROOT / 'research/milestone-weighted'


def prepare(name):
    if name not in ('milestone-weighted','milestone-weighted-lean','milestone-weighted-history','milestone-weighted-gross',
                    'milestone-weighted-trace','milestone-weighted-trace-history','milestone-weighted-trace-gross',
                    'milestone-weighted-trace-entry','milestone-weighted-trace-reverse',
                    'milestone-weighted-trace-rollback','milestone-weighted-trace-beneficiary'):
        raise Blocked('unknown_local_weighted_candidate')
    raw = (ROOT / 'references/lp_entry_exit_fee_ledger.py').read_bytes()
    frozen = json.loads((BASE / 'reference-freeze.json').read_bytes())
    if sha256(raw).hexdigest() != frozen['reference_sha256']:
        raise Blocked('weighted_reference_changed')
    module = ModuleType('independent_weighted_reference')
    exec(compile(raw,'references/lp_entry_exit_fee_ledger.py','exec'),module.__dict__)
    rows = module.build_reference()['expected_measurements']
    if rows != frozen['expected']:
        raise Blocked('weighted_reference_disagrees')
    measurements, checks = {},[]
    for index,row in enumerate(rows,1):
        label,value = row['symbol'].replace('_','-'),row['expected']
        unit = ('status' if label.startswith('reject-') or label.endswith('-rounding') or label=='all-transitions-reconciled'
            else 'lp-share' if name.startswith('milestone-weighted-trace') and (label.endswith('-supply') or label.endswith('-shares'))
            else 'asset-unit')
        measurements[label] = {'property':f'WEIGHTED-{index:02}','unit':unit,'origin':'independent_reference'}
        checks.append({'id':label,'requirement':'lp-entry-exit-fee-ledger','purpose':'assessment',
            'assumptions':'Fixed X squared Y pool; two approved LPs; ordinary assets; exact fee indices on representable scale 600.',
            'limit':'Finite local trace; no arbitrary weights, rational denominators, unusual assets or deployed assurance.',
            'when':None,'assert':{'relation':'equal','left':{'fact':label},'right':{'value':value,'unit':unit}}})
    policy = {'schema':1,'description':'Weighted pool entry, exit and historical LP fee entitlement.',
        'route':'solidity','provenance':'Independent Fraction reference frozen before candidate runtime; sha256 '+frozen['reference_sha256'],
        'recording_order':list(measurements),'measurements':measurements,'checks':checks}
    policy_path = 'specifications/interfaces/'+name+'.json'
    put(ROOT / policy_path,encoded(policy))
    recipe = {'schema':1,'name':name,'project':name,'alias':'pool','route':'solidity','profile':'recorded-relations',
        'description':'Approved educational 2:1 weighted LP accounting with raw independently assessed measurements.',
        'source':'assessments/'+name,'source_root':'contracts',
        'files':{'sources':['contracts/Asset.sol','contracts/Pool.sol'],'tests':['contracts/Recorder.sol'],'documentation':[]},
        'settings':package_preparation.SETTINGS['solidity'],
        'interface':{'path':policy_path,'sha256':sha256(encoded(policy)).hexdigest()},
        'unassessed':['General weighted powers, nonrepresentable fee denominators, arbitrary tokens and production deployment.']}
    recipe_path = 'specifications/preparations/'+name+'.json'
    put(ROOT / recipe_path,encoded(recipe))
    preview = package_preparation.prepare(ROOT,recipe_path,sha256(encoded(recipe)).hexdigest())
    if preview['status'] != 'ready_for_review':
        raise Blocked('weighted_preparation_not_ready '+json.dumps(preview['issues']))
    prepared = package_preparation.prepare(ROOT,recipe_path,sha256(encoded(recipe)).hexdigest(),
        write=True,preview_pin=preview['preparation_sha256'])
    put(BASE / name / 'preparation.json',encoded(prepared))
    return prepared


def run(name):
    prepared = prepare(name)
    queue = Queue(ROOT / 'runs/queue.sqlite3')
    with closing(queue.db):
        marker = BASE / name / 'identity.json'
        if marker.exists():
            identity = json.loads(marker.read_bytes())['id']
        else:
            binding = prepared['workflow']
            identity = assessment_workflow.start(ROOT,queue,binding['path'],binding['sha256'],assessment.attach_scope)
            put(marker,encoded({'id':identity,'workflow':binding}))
        assessment_workflow.execute(ROOT,queue,identity,assessment.execute,assessment.attach_scope)
        result = assessment_workflow.report(ROOT,queue,identity,lambda job:assessment.report(queue,job))
        for job in {row['job'] for row in result['packages'].values()}:
            assessment.publish_export(ROOT,job,assessment.report(queue,job))
        put(BASE / name / 'result.json',encoded(result))
    return {'name':name,'id':identity,'counts':result['analysis']['status_counts'],
        'job':result['packages']['pool']['job']}


if __name__ == '__main__':
    if len(sys.argv)!=3 or sys.argv[1] not in ('prepare','--execute-approved'):
        raise Blocked('explicit_candidate_and_action_required')
    result = run(sys.argv[2]) if sys.argv[1]=='--execute-approved' else prepare(sys.argv[2])
    print(json.dumps(result))
