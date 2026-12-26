"""Generate input-only cohort recorders and typed projections of frozen expectations."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from ethereum_hash import keccak
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import package_preparation

BASE=ROOT/'research/advanced-program/financial'
PREFIX='advanced-cohort-'


def scalar(value):return value['positive']-value['negative']


def calldata(action):
    kind=action['kind'];marks=action['marks']
    if kind=='initialize':signature='initialize(uint256,uint256[2])';values=[action['account'],*marks]
    elif kind=='fund':signature='fund(int256[2],uint256[2])';values=[*[scalar(x) for x in action['rates']],*marks]
    elif kind=='withdraw':signature='withdraw(uint256,uint256,uint256[2])';values=[action['account'],action['amount'],*marks]
    elif kind=='liquidate':signature='liquidate(uint256,uint256,uint256[2])';values=[action['account'],action['instrument'],*marks]
    else:raise Blocked('cohort_operation_unreviewed')
    return keccak(signature.encode())[:4]+b''.join((value%(2**256)).to_bytes(32,'big') for value in values)


def projection(symbol):
    parts=symbol.split('.');index=int(parts[1]);tail=parts[2:];slot=str(index+1)
    if tail==['accepted']:return f'(accepted[{slot}]?1:0)'
    if tail==['state_unchanged']:return f'(unchanged[{slot}]?1:0)'
    side=tail.pop(0);container='beforeState' if side=='before' else 'afterState'
    sign=None
    if tail[-1] in ('positive','negative'):sign=tail.pop()
    if tail[0]=='reconciliation_total':field=50
    elif tail[0]=='state':
        if tail[1]=='accounts':
            start=12+9*int(tail[2]);name=tail[3]
            field=start+{'active':0,'cash':1,'quantity':2,'entry':4,'funding_paid':6,'debt':7}[name]
            if name in ('quantity','entry'):field+=int(tail[4])
        elif tail[1]=='withdrawn_cash':
            return f'uint256({container}[{slot}][20]+{container}[{slot}][29])'
        else:field={'insurance':7,'keeper_cash':8,'funding_counterparty_cash':9,'realized_counterparty_cash':10,'initial_total':11}[tail[1]]
    elif tail[0]=='valuation':
        field=32+9*int(tail[1])+{'instrument_pnl':0,'pnl':2,'equity':3,'instrument_notional':4,'gross':6,'maintenance':7,'healthy':8}[tail[2]]
        if tail[2] in ('instrument_pnl','instrument_notional'):field+=int(tail[3])
    else:raise Blocked('cohort_symbol_not_mapped '+symbol)
    value=f'{container}[{slot}][{field}]'
    return f'magnitude({value},{"true" if sign=="negative" else "false"})' if sign else f'uint256({value})'


RECORDER='''// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./Cohort.sol";
contract Recorder {
    event Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d);
    event CohortState(uint256 step,bool afterOperation,bool valued,bytes values);
    event FinancialAction(uint256 step,address actor,bytes input,bool committed,bytes returned);
    mapping(uint256=>int256[]) private beforeState;
    mapping(uint256=>int256[]) private afterState;
    mapping(uint256=>bool) private accepted;
    mapping(uint256=>bool) private unchanged;
    Cohort private cohort;
    function magnitude(int256 value,bool negative) private pure returns(uint256) {
        return negative ? (value<0?uint256(-value):0) : (value>0?uint256(value):0);
    }
    function capture(uint256 step,bool afterOperation,uint256[2] memory marks,bool valued) private {
        int256[] memory values=valued?cohort.snapshot(marks):cohort.state();
        if(afterOperation)afterState[step]=values;else beforeState[step]=values;
        bytes memory packed;
        for(uint256 i;i<values.length;i++){
            require(values[i]>=type(int128).min&&values[i]<=type(int128).max,"packing");
            packed=bytes.concat(packed,bytes16(uint128(int128(values[i]))));
        }
        emit CohortState(step,afterOperation,valued,packed);
    }
    function action(uint256 step,bytes memory input,uint256[2] memory marks,bool valued) private {
        bytes32 beforeStored=keccak256(abi.encode(cohort.state()));
        capture(step,false,marks,valued);
        (bool ok,bytes memory returned)=address(cohort).call(input);
        accepted[step]=ok;
        unchanged[step]=beforeStored==keccak256(abi.encode(cohort.state()));
        emit FinancialAction(step,address(this),input,ok,returned);
        capture(step,true,marks,valued);
    }
    function test_RecordObservations() public {
CONSTRUCTOR
ACTIONS
OBSERVATIONS
    }
}
'''


def generate():
    frozen=json.loads((BASE/'cohort-freeze.json').read_bytes());rows=[]
    for scenario in frozen['scenarios']:
        name=PREFIX+scenario['id'];target=ROOT/'assessments'/name/'contracts'
        put(target/'Cohort.sol',(ROOT/'assessments/advanced-cohort/contracts/Cohort.sol').read_bytes())
        initial=scenario['initial'];quantities=[[scalar(q) for q in account] for account in initial['positions']]
        constructor=('        int256[2][2] memory q=['+','.join('['+','.join(f'int256({q})' for q in account)+']' for account in quantities)+'];\n'
            '        cohort=new Cohort(['+','.join(f'uint256({value})' for value in initial['cash'])+f'],{initial["insurance"]},q);')
        actions=[]
        for step,row in enumerate(scenario['actions'],1):
            action=row['input'];marks=action['marks'];valued=all(type(value) is int and 0<value<=10**9 for value in marks)
            actions.append(f'        action({step},hex"{calldata(action).hex()}",['+','.join(f'uint256({value})' for value in marks)+f'],{str(valued).lower()});')
        observations=[f'        emit Observation({index},{projection(row["symbol"])},0,0,0);' for index,row in enumerate(scenario['expected'],1)]
        recorder=RECORDER.replace('CONSTRUCTOR',constructor).replace('ACTIONS','\n'.join(actions)).replace('OBSERVATIONS','\n'.join(observations))
        put(target/'Recorder.sol',recorder.encode());rows.append({'name':name,'actions':len(actions),'expectations':len(observations)})
    put(BASE/'cohort-recorders.json',encoded({'schema':1,'packages':rows,'source':'Inputs only from separately frozen scenarios; expected numbers are absent from recorder.',
        'bad_dimensions':'Short fixed-array calldata exercises ABI framing rejection; it does not claim a dynamic array-length branch.'}));return rows


def prepare_package(name):
    if not name.startswith(PREFIX):raise Blocked('cohort_name')
    frozen=json.loads((BASE/'cohort-freeze.json').read_bytes())
    for key in ('reference','policy'):
        binding=frozen[key]
        if sha256((ROOT/binding['path']).read_bytes()).hexdigest()!=binding['sha256']:raise Blocked('cohort_reference_changed')
    scenario_id=name[len(PREFIX):].split('--',1)[0]
    scenario=next(row for row in frozen['scenarios'] if row['id']==scenario_id)
    artifact=name
    if '--' in name:
        scenario_alias={'funding-withdrawal':'fund','partial-insurance':'insurance','positive-realization':'realize'}[scenario_id]
        control_alias={'funding-sign':'sign','net-maintenance':'margin','close-all':'close','keeper-floor':'keeper',
            'insurance':'cap','debt-reset':'debt','repair':'repair'}[name.split('--',1)[1]]
        artifact='adv-cohort-'+scenario_alias+'-'+control_alias
    measurements={};checks=[]
    for index,row in enumerate(scenario['expected'],1):
        label=f'measurement-{index:02}';unit='status' if row['symbol'].endswith(('accepted','state_unchanged','healthy','active')) else 'quote-unit'
        measurements[label]={'property':f'COHORT-{index:02}','unit':unit,'origin':'independent_reference'}
        checks.append({'id':label,'requirement':'perp-cohort-margin','purpose':'assessment',
            'assumptions':'Two accounts/instruments; signed exact quote units, gross maintenance, configured funding, selective settlement and finite insurance.',
            'limit':'Fixed educational internal accounting; no authorization, market-price, execution-liquidity, flash-resistance or general margin adequacy claim.',
            'when':None,'assert':{'relation':'equal','left':{'fact':label},'right':{'value':row['expected'],'unit':unit}}})
    interface={'schema':1,'description':'Cohort '+scenario_id,'route':'solidity',
        'provenance':'Independent signed integer reference '+frozen['reference']['sha256'],
        'recording_order':list(measurements),'measurements':measurements,'checks':checks}
    path='specifications/interfaces/'+artifact+'.json';put(ROOT/path,encoded(interface))
    recipe={'schema':1,'name':artifact,'project':artifact,'alias':'pool','route':'solidity','profile':'recorded-relations',
        'description':'Approved educational signed portfolio accounting observation.','source':'assessments/'+name,'source_root':'contracts',
        'files':{'sources':['contracts/Cohort.sol'],'tests':['contracts/Recorder.sol'],'documentation':[]},
        'settings':package_preparation.SETTINGS['solidity'],'interface':{'path':path,'sha256':sha256(encoded(interface)).hexdigest()},
        'unassessed':['Real collateral, authorization, oracle truth, liquidation liquidity and production deployment.']}
    path='specifications/preparations/'+artifact+'.json';put(ROOT/path,encoded(recipe));pin=sha256(encoded(recipe)).hexdigest()
    preview=package_preparation.prepare(ROOT,path,pin)
    if preview['status']!='ready_for_review':raise Blocked('cohort_preparation '+json.dumps(preview['issues']))
    prepared=package_preparation.prepare(ROOT,path,pin,write=True,preview_pin=preview['preparation_sha256'])
    put(BASE/name/'preparation.json',encoded(prepared));return prepared


if __name__=='__main__':
    if sys.argv[1:]==['generate']:print(json.dumps(generate()))
    else:raise Blocked('expected_cohort_action')
