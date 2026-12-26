"""Freeze separate educational cases and labels, then grade actual source/evidence outcomes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import package_evidence
import solana_native_evidence as native
import weighted_transition_evidence as weighted

BASE=ROOT/'research/milestone-evaluation'
LABEL=ROOT/'tests/labels/milestone-evaluation.json'
CASES=[('N01','native','clean'),('N02','native','no-signer'),('N03','native','wrong-owner-evidence'),
    ('N04','native','simulation-persisted'),('N05','native','duplicate-case'),('N06','native','sbf-equivalence'),
    ('N07','native','boolean-schema'),('N08','native','executable-branch-claim'),
    ('W01','weighted','clean'),('W02','weighted','history'),('W03','weighted','gross'),
    ('W04','weighted','changed-summary'),('W05','weighted','missing-state'),('W06','weighted','changed-state'),
    ('W07','weighted','general-rational-claim'),('W08','weighted','original-recorder')]


def freeze():
    cases={'schema':1,'cases':[{'id':identity,'route':route,'scenario':scenario} for identity,route,scenario in CASES],
        'limits':'Development-authored educational source controls and evidence alterations; not blinded and no production-generalization score.'}
    labels={'N01':('satisfied',27),'N02':('violated',1),'N03':('incomplete',None),'N04':('incomplete',None),
        'N05':('incomplete',None),'N06':('unsupported',None),'N07':('incomplete',None),'N08':('unsupported',None),
        'W01':('satisfied',64),'W02':('violated',23),'W03':('violated',45),'W04':('incomplete',None),
        'W05':('incomplete',None),'W06':('incomplete',None),'W07':('unsupported',None),'W08':('incomplete',None)}
    rubric={'schema':1,'expected':{key:{'verdict':value[0],'numeric':value[1]} for key,value in labels.items()},
        'custody':'Separate local-lead key; no external label custodian or blinded holdout claim.',
        'classification':'Source defects, evidence alterations, missing execution and unsupported generalization graded separately.'}
    put(BASE/'cases.json',encoded(cases));put(LABEL,encoded(rubric))
    commitment={'schema':1,'cases_sha256':sha256(encoded(cases)).hexdigest(),'labels_sha256':sha256(encoded(rubric)).hexdigest(),
        'cases':len(CASES),'frozen_before_scoring':True,'previous_32_case_keys_changed':False,
        'ai_comparison':'not measured by this supplemental evaluation'}
    put(BASE/'commitment.json',encoded(commitment))
    return commitment


def native_result(scenario):
    if scenario in ('sbf-equivalence','executable-branch-claim'):
        return {'verdict':'unsupported','numeric':None}
    pin='3621268a7ace4660d9cd4d3f989c5234376756120af72b8e22b0300be535ee23' if scenario=='no-signer' else 'cd48b174ac840e3a2fee50a2da79ea9c8e13590819b0fa0c8f1b5d4f66057046'
    run='341656d613f04d02b0ce9b0b3374a3ba' if scenario=='no-signer' else '80684017e6ac424ba0adcbd742c2f129'
    source='assessments/solana-ledger-no-signer' if scenario=='no-signer' else 'assessments/solana-ledger'
    report=json.loads((ROOT/f'runs/solana-native/{pin}/{run}/stdout.json').read_bytes())
    rows=[json.loads(line) for line in report['stdout'].splitlines()]
    if scenario=='wrong-owner-evidence':rows[0]['before'][3]['owner']='00'*32
    if scenario=='simulation-persisted':rows[0]['after_simulation']=rows[0]['after']
    if scenario=='duplicate-case':rows.append(deepcopy(rows[0]))
    if scenario=='boolean-schema':report['schema']=True
    report['stdout']='\n'.join(json.dumps(row) for row in rows)+'\n'
    try:result=native.grade(ROOT,report,source,pin)
    except Blocked:return {'verdict':'incomplete','numeric':None}
    if scenario in ('clean','no-signer'):
        return {'verdict':'satisfied' if result['status']=='verified' else 'violated',
            'numeric':result['transaction_cases'] if result['status']=='verified' else len({row['case'] for row in result['differences']})}
    return {'verdict':'incomplete' if result['status']!='verified' else 'satisfied','numeric':None}


def weighted_result(scenario):
    if scenario=='general-rational-claim':return {'verdict':'unsupported','numeric':None}
    job={'clean':'42daa196892d4e8282fa6bfd5dbd1af7','history':'42ec7ac529874488bffdc7a67f718690',
        'gross':'a692efb27c8841f1b1c385681b63bf88','original-recorder':'85696eb21a2248bfa0b1fc8f3f6cc8f4'}.get(scenario,'42daa196892d4e8282fa6bfd5dbd1af7')
    report=json.loads((ROOT/f'runs/exports/{job}.json').read_bytes())
    forge=next(row for row in report['artifact']['observation']['tools'] if row['tool']=='forge-package')
    if report['status']!='completed' or forge['status']!='completed':return {'verdict':'incomplete','numeric':None}
    if scenario=='changed-summary':
        forge['observations'][0][1]+=1
        if package_evidence.decode_forge(forge)!=forge['observations']:
            return {'verdict':'incomplete','numeric':None}
    if scenario in ('missing-state','changed-state'):
        document=json.loads(forge['stdout'])
        logs=next(iter(document.values()))['test_results']['test_RecordObservations()']['logs']
        state=next(row for row in logs if row['topics']==[weighted.STATE])
        if scenario=='missing-state':logs.remove(state)
        else:
            raw=bytearray.fromhex(state['data'][2:]);raw[128+161+7]^=1;state['data']='0x'+raw.hex()
        forge['stdout']=json.dumps(document)
    try:raw_grade=weighted.inspect(ROOT,forge)
    except Blocked:return {'verdict':'incomplete','numeric':None}
    if scenario in ('missing-state','changed-state'):
        return {'verdict':'incomplete' if raw_grade['status']!='verified' else 'satisfied','numeric':None}
    expected=json.loads((ROOT/'research/milestone-weighted/reference-freeze.json').read_bytes())['expected']
    samples=package_evidence.decode_forge(forge)
    failed=sum(row[1]!=rule['expected'] for row,rule in zip(samples,expected))
    if failed and raw_grade['status']=='verified':raise Blocked('source_and_scalar_verdict_disagree')
    return {'verdict':'violated' if failed else 'satisfied','numeric':failed if failed else len(samples)}


def run():
    commitment=json.loads((BASE/'commitment.json').read_bytes())
    for path,key in ((BASE/'cases.json','cases_sha256'),(LABEL,'labels_sha256')):
        if sha256(path.read_bytes()).hexdigest()!=commitment[key]:raise Blocked('supplemental_key_or_case_changed')
    rows={}
    for identity,route,scenario in CASES:
        rows[identity]=native_result(scenario) if route=='native' else weighted_result(scenario)
    labels=json.loads(LABEL.read_bytes())['expected']
    result={'schema':1,'cases':len(rows),'matched':sum(value==labels[key] for key,value in rows.items()),
        'predictions':rows,'differences':[key for key in rows if rows[key]!=labels[key]],
        'labels_sha256':commitment['labels_sha256'],'cases_sha256':commitment['cases_sha256'],
        'limits':'Local development cases, separate key, no blinded production or AI improvement claim.'}
    put(BASE/'results.json',encoded(result))
    return result


if __name__=='__main__':
    if sys.argv[1:]==['freeze']:result=freeze()
    elif sys.argv[1:]==['score']:result=run()
    else:raise Blocked('expected_freeze_or_score')
    print(json.dumps(result))
