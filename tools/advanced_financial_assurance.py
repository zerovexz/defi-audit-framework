"""Prepare advanced educational financial workflows from separately frozen exact states."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
import assessment
import assessment_workflow
from foundation import Blocked
from phase2 import Queue
import package_preparation
from package_preparation import encoded
from product_acceptance import put

BASE=ROOT/'research/advanced-program/financial'


def concentrated_state(state):
    price=state['sqrt_price_units']
    if price['d']!=1:raise Blocked('nonrepresentable_reference_price')
    return [1,price['n'],state['active_liquidity'],state['direction_code'],
        *[state[group][asset] for group in ('reserves','fees') for asset in ('X','Y')],
        *[state['credits'][actor][asset] for actor in ('A','B') for asset in ('X','Y')],
        *[state['wallets'][actor][asset] for actor in ('A','B','T') for asset in ('X','Y')],
        state['custody']['X'],state['custody']['Y'],30000,30000]


def concentration_rows(frozen):
    rows=[{'symbol':f'accepted-{index:02}','expected':int(row['result']['accepted']),'unit':'status'}
        for index,row in enumerate(frozen['states'],1)]
    for step in range(2,6):
        values=concentrated_state(frozen['states'][step-1]['after'])
        rows.extend({'symbol':f'step-{step:02}-field-{field:02}','expected':values[field],'unit':'asset-unit'} for field in range(4,8))
    final=concentrated_state(frozen['states'][-1]['after'])
    rows.extend({'symbol':f'final-field-{field:02}','expected':value,
        'unit':'status' if field in (0,3) else 'sqrt-price-unit' if field==1 else 'liquidity-unit' if field==2 else 'asset-unit'}
        for field,value in enumerate(final))
    return rows


def prepare(name):
    if name.startswith('advanced-cohort-'):
        from advanced_cohort_assurance import prepare_package
        return prepare_package(name)
    if name not in ('advanced-concentrated','advanced-concentrated-corrected','advanced-concentrated-stale',
        'advanced-concentrated-boundary','advanced-concentrated-rounding','advanced-concentrated-gross','advanced-concentrated-beneficiary',
        'advanced-concentrated-repair-a','advanced-concentrated-repair-b'):
        raise Blocked('unknown_advanced_financial_candidate')
    frozen=json.loads((BASE/'concentrated-freeze.json').read_bytes())
    for key in ('reference','policy'):
        row=frozen[key]
        if sha256((ROOT/row['path']).read_bytes()).hexdigest()!=row['sha256']:raise Blocked('financial_reference_changed')
    rows=concentration_rows(frozen);measurements={};checks=[]
    for index,row in enumerate(rows,1):
        label=row['symbol'];unit=row['unit']
        measurements[label]={'property':f'RANGE-{index:02}','unit':unit,'origin':'independent_reference'}
        checks.append({'id':label,'requirement':'concentrated-position-crossing','purpose':'assessment',
            'assumptions':'Two fixed adjacent ranges, ordinary assets, integer sqrt-price scale 1000000, segment ceil-input/floor-output and LP fee credits.',
            'limit':'Finite educational sequence; full state is independently compared separately. No arbitrary tick, liquidity or token compatibility.',
            'when':None,'assert':{'relation':'equal','left':{'fact':label},'right':{'value':row['expected'],'unit':unit}}})
    policy={'schema':1,'description':'Two-range crossing, reversal, rounded trades and fee claims.',
        'route':'solidity','provenance':'Independent Fraction reference '+frozen['reference']['sha256'],
        'recording_order':list(measurements),'measurements':measurements,'checks':checks}
    path='specifications/interfaces/'+name+'.json';put(ROOT/path,encoded(policy))
    recipe={'schema':1,'name':name,'project':name,'alias':'pool','route':'solidity','profile':'recorded-relations',
        'description':'Approved educational concentrated liquidity implementation and full-state observer.',
        'source':'assessments/'+name,'source_root':'contracts',
        'files':{'sources':['contracts/Asset.sol','contracts/RangePool.sol'],'tests':['contracts/Recorder.sol'],'documentation':[]},
        'settings':package_preparation.SETTINGS['solidity'],'interface':{'path':path,'sha256':sha256(encoded(policy)).hexdigest()},
        'unassessed':['General concentrated-liquidity AMMs, unusual assets, live pricing and production deployment.']}
    path='specifications/preparations/'+name+'.json';put(ROOT/path,encoded(recipe));pin=sha256(encoded(recipe)).hexdigest()
    preview=package_preparation.prepare(ROOT,path,pin)
    if preview['status']!='ready_for_review':raise Blocked('advanced_financial_preparation '+json.dumps(preview['issues']))
    prepared=package_preparation.prepare(ROOT,path,pin,write=True,preview_pin=preview['preparation_sha256'])
    put(BASE/name/'preparation.json',encoded(prepared));return prepared


def run(name):
    prepared=prepare(name);queue=Queue(ROOT/'runs/queue.sqlite3')
    with closing(queue.db):
        marker=BASE/name/'identity.json'
        if marker.exists():identity=json.loads(marker.read_bytes())['id']
        else:
            binding=prepared['workflow']
            identity=assessment_workflow.start(ROOT,queue,binding['path'],binding['sha256'],assessment.attach_scope)
            put(marker,encoded({'id':identity,'workflow':binding}))
        assessment_workflow.execute(ROOT,queue,identity,assessment.execute,assessment.attach_scope)
        result=assessment_workflow.report(ROOT,queue,identity,lambda job:assessment.report(queue,job))
        for job in {row['job'] for row in result['packages'].values()}:assessment.publish_export(ROOT,job,assessment.report(queue,job))
        put(BASE/name/'result.json',encoded(result))
    return {'name':name,'id':identity,'counts':result['analysis']['status_counts'],'job':result['packages']['pool']['job']}


if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1] not in ('prepare','--execute-approved'):raise Blocked('expected_financial_action')
    print(json.dumps(run(sys.argv[2]) if sys.argv[1]=='--execute-approved' else prepare(sys.argv[2])))
