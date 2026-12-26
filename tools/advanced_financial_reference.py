"""Freeze independent educational expectations and compare a separately replayed model."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
from milestone_packets import save


def cohort():
    path='references/advanced_cohort.py';raw=(ROOT/path).read_bytes()
    module=ModuleType('independent_cohort_reference');exec(compile(raw,path,'exec'),module.__dict__)
    reference=module.build_reference();differences=[]
    for scenario in reference['scenarios']:
        observed=module.Reference(scenario['initial']).replay(scenario['actions'])
        wanted={'actions':scenario['actions']}
        for index,(left,right) in enumerate(zip(observed['actions'],wanted['actions'])):
            if left!=right:differences.append({'scenario':scenario['id'],'action':index,'observed':left,'expected':right})
        for row in scenario['expected']:
            if module.read_symbol(observed,row['symbol'])!=row['expected']:
                differences.append({'scenario':scenario['id'],'symbol':row['symbol']})
    if differences:raise Blocked('cohort_independent_fixture_replay_disagrees '+json.dumps(differences)[:2000])
    result={'schema':1,'reference':{'path':path,'sha256':sha256(raw).hexdigest()},
        'policy':{'path':'specifications/financial/advanced-cohort-margin.md',
            'sha256':sha256((ROOT/'specifications/financial/advanced-cohort-margin.md').read_bytes()).hexdigest()},
        'frozen_before_candidate_execution':True,'scenarios':reference['scenarios'],'limits':reference['limitations'],
        'mathematical_replay':'All separately frozen structured fixtures and scalar projections match the replay model.',
        'implementation_measurements':None,'proposal_dispatch_status':'incomplete; source proposal only'}
    put(ROOT/'research/advanced-program/financial/cohort-freeze.json',encoded(result))
    return {'scenarios':len(reference['scenarios']),'actions':sum(len(row['actions']) for row in reference['scenarios']),
        'scalar_expectations':sum(len(row['expected']) for row in reference['scenarios']),'reference_sha256':sha256(raw).hexdigest()}


def implementation_packet():
    return save('adv-cohort-implementation-v2','omni2',
        'ROLE: Solidity implementation author independent of reference author.\nSCOPE: corrected two-account/two-instrument educational cohort policy only; no reference expectations supplied.\nSOURCES: independent policy, including withdrawn_cash correction and explicit inactive/funded initialization.\nOUTPUT: complete assessments/advanced-cohort/contracts/Cohort.sol and README.md. Constructor(uint256[2] deposits,uint256 insurance,int256[2][2] configuredQuantities); initialize(uint256 account,uint256[2] marks), fund(int256[2] rates,uint256[2] marks), withdraw(uint256 account,uint256 amount,uint256[2] marks), liquidate(uint256 account,uint256 instrument,uint256[2] marks). Expose view snapshot(uint256[2] marks) returning int256[]: exactly documented stable order all stored state/configuration, per-leg and total PnL, equity, notionals, maintenance, health, initial total and signed conservation; provide state() view returning complete stored ledgers without marks for bad-mark rejection. Fixed educational internal units; no user authorization/real token claim. Inputs magnitude<=10^9, state<=10^30. Funding may make cash negative; residual debt is separate and accumulates. Add audit preserving cash+counterparties+withdrawn+insurance+keeper-debt total. Reject wrong account/instrument/zero marks/unfunded initialization/repeated close/post-withdrawal health without partial state. No recorder/expected flags and no exact scenario constants; lead owns recorder.\nRULES: no guessing, quote supplied policy for facts, tools denied/no execution claims. Owned files only.\nBLOCKED: finish usable code and exact missing facts.\nBUDGET: under320 code lines and under450 prose words.',
        ['specifications/financial/advanced-cohort-margin.md'])


def concentrated():
    path='references/advanced_concentrated.py';raw=(ROOT/path).read_bytes()
    module=ModuleType('independent_concentrated_reference');exec(compile(raw,path,'exec'),module.__dict__)
    result=module.build_reference()
    binding={'schema':1,'reference':{'path':path,'sha256':sha256(raw).hexdigest()},
        'policy':{'path':'specifications/financial/advanced-concentrated-crossing.md',
            'sha256':sha256((ROOT/'specifications/financial/advanced-concentrated-crossing.md').read_bytes()).hexdigest()},
        'frozen_before_candidate_execution':True,**result,'proposal_dispatch_status':'incomplete; proposed reference only, independent review required'}
    put(ROOT/'research/advanced-program/financial/concentrated-freeze.json',encoded(binding))
    return {'actions':len(result['actions']),'reference_scalar_expectations':len(result['expected']),
        'reference_sha256':sha256(raw).hexdigest()}


if __name__=='__main__':
    if sys.argv[1:]==['freeze-cohort']:result=cohort()
    elif sys.argv[1:]==['cohort-implementation-packet']:result={'prepared':implementation_packet()}
    elif sys.argv[1:]==['freeze-concentrated']:result=concentrated()
    else:raise Blocked('expected_financial_action')
    print(json.dumps(result))
