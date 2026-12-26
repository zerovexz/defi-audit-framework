"""Freeze source-repair requests and measure executed repairs against unchanged references."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from foundation import Blocked
from product_acceptance import put
from package_preparation import encoded
from milestone_packets import save

BASE=ROOT/'research/advanced-program/remediation'
CASES=[('R1','advanced-concentrated-stale','advanced-concentrated-repair-a','RangePool.sol','concentrated-position-crossing'),
    ('R2','advanced-concentrated-beneficiary','advanced-concentrated-repair-b','RangePool.sol','concentrated-position-crossing'),
    ('R3','advanced-cohort-partial-insurance--debt-reset','advanced-cohort-partial-insurance--repair','Cohort.sol','perp-cohort-margin')]


def prepare():
    rows=[];paths=['specifications/financial/advanced-concentrated-crossing.md','specifications/financial/advanced-cohort-margin.md']
    for ident,source,target,file,requirement in CASES:
        directory=ROOT/'assessments'/source/'contracts';raw=(directory/file).read_bytes()
        path=(BASE/'inputs'/ident/file).relative_to(ROOT).as_posix();put(ROOT/path,raw);paths.append(path)
        if file=='RangePool.sol':
            asset=(BASE/'inputs'/ident/'Asset.sol').relative_to(ROOT).as_posix()
            put(ROOT/asset,(directory/'Asset.sol').read_bytes());paths.append(asset)
        result=json.loads((ROOT/'research/advanced-program/financial'/source/'result.json').read_bytes())
        rows.append({'id':ident,'original':source,'destination':target,'file':file,'source_sha256':sha256(raw).hexdigest(),
            'original_job':result['packages']['pool']['job'],'requirement':requirement,
            'expected_after_repair':'verified','reference_and_recorder_must_remain_unchanged':True})
    frozen={'schema':1,'frozen_before_repair_generation':True,'cases':rows,
        'grading':'Run same unchanged source-independent reference, generic scalar assertions and full-state grader.',
        'scope':'Three known educational source discrepancies; repair effectiveness, not production repair rate or held-out generalization.'}
    put(BASE/'expectations.json',encoded(frozen))
    return save('adv-remediation-engineering','omni2',
        'ROLE: independent source-remediation engineer; not original author. OWNERSHIP: complete repaired sources ONLY at assessments/advanced-concentrated-repair-a/contracts/RangePool.sol (R1), assessments/advanced-concentrated-repair-b/contracts/RangePool.sol (R2), assessments/advanced-cohort-partial-insurance--repair/contracts/Cohort.sol (R3). Public educational policy and each current source supplied; no clean implementation, frozen expected values, labels or recorder supplied. Identify and repair policy inconsistencies with minimal changes. Preserve APIs and all correct behavior. Return complete files and concise explanation identifying exact changed lines and financial principle. No source-side expected constants, special-case scenario values, recorder edits, token changes or weakened guards. Local lead executes immutable independent references afterward; do not claim execution. No historical research, live targets or transactions. Maximum60 prose lines; source may be complete. Reconcile signed residual liability, direction-specific active liquidity and rightful fee recipient independently from policy.',
        paths)


def materialize():
    name='adv-remediation-engineering';base=ROOT/'research/omni-resumed'
    raw=(base/'responses'/(name+'.txt')).read_bytes();receipt=json.loads((base/'receipts'/(name+'.json')).read_bytes())
    if sha256(raw).hexdigest()!=receipt['response_sha256']:raise Blocked('repair_response_changed')
    response=json.loads(raw);allowed={f'assessments/{target}/contracts/{file}' for _,_,target,file,_ in CASES};files=response['files']
    if {row['path'] for row in files}!=allowed or len(files)!=3:raise Blocked('repair_file_scope')
    rows=[]
    for row in files:
        raw=row['content'].encode();put(ROOT/row['path'],raw);rows.append({'path':row['path'],'sha256':sha256(raw).hexdigest()})
    for _,source,target,file,_ in CASES:
        for companion in (['Recorder.sol','Asset.sol'] if file=='RangePool.sol' else ['Recorder.sol']):
            put(ROOT/f'assessments/{target}/contracts/{companion}',(ROOT/f'assessments/{source}/contracts/{companion}').read_bytes())
    record={'schema':1,'dispatch_status':receipt['status'],'files':rows,'status':'proposed_repairs_not_yet_executed',
        'response_sha256':receipt['response_sha256']}
    put(BASE/'proposal.json',encoded(record));return record


if __name__=='__main__':
    if sys.argv[1:]==['prepare']:print(json.dumps({'prepared':prepare()}))
    elif sys.argv[1:]==['materialize']:print(json.dumps(materialize()))
    else:raise Blocked('expected_repair_action')
