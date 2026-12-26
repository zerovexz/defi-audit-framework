"""Inspect original action and complete financial-state logs, independently of scalar sampling."""
from hashlib import sha256
import json

from ethereum_hash import keccak
from foundation import Blocked
from package_gate import unique_fields
import sequence_properties

RANGE_STATE='0x'+keccak(b'FinancialState(uint256,bool,uint256[])').hex()
COHORT_STATE='0x'+keccak(b'CohortState(uint256,bool,bool,bytes)').hex()
ACTION='0x'+keccak(b'FinancialAction(uint256,address,bytes,bool,bytes)').hex()


def word(data,index):
    start=32*index
    if start+32>len(data):raise Blocked('financial_abi_truncated')
    return int.from_bytes(data[start:start+32],'big')


def dynamic(data,index,head):
    offset=word(data,index)
    if offset<head*32 or offset%32 or offset+32>len(data):raise Blocked('financial_abi_offset')
    size=word(data,offset//32)
    if size>8192 or offset+32+size>len(data):raise Blocked('financial_abi_size')
    return data[offset+32:offset+32+size]


def logs(tool):
    if tool.get('status')!='completed' or tool.get('exit_code')!=0:raise Blocked('financial_runtime_incomplete')
    raw=tool['stdout']
    if type(raw) is not str or len(raw.encode())>1<<20:raise Blocked('financial_transcript_limit')
    document=json.loads(raw,object_pairs_hook=unique_fields);suite,=document.values()
    tests=suite['test_results']
    if set(tests)!={'test_RecordObservations()'} or tests['test_RecordObservations()']['status']!='Success':
        raise Blocked('financial_recorder_incomplete')
    return tests['test_RecordObservations()']['logs']


def observed(tool,kind,count):
    topic=RANGE_STATE if kind=='range' else COHORT_STATE
    states={};actions={};events=[];emitter=None
    for row in logs(tool):
        if row['topics'] not in ([topic],[ACTION]):continue
        if emitter is None:emitter=row['address']
        if row['address']!=emitter:raise Blocked('financial_observer_changed')
        data=bytes.fromhex(row['data'].removeprefix('0x'));step=word(data,0)
        if row['topics']==[ACTION]:
            if step in actions or not 1<=step<=count or word(data,3) not in (0,1) or word(data,1)>=2**160:
                raise Blocked('financial_action_multiplicity')
            actions[step]={'actor':f'{word(data,1):040x}','input':dynamic(data,2,5).hex(),
                'committed':bool(word(data,3)),'returned':dynamic(data,4,5).hex()}
            events.append((step,'action'))
        else:
            phase=word(data,1)
            if phase not in (0,1) or (step,phase) in states or not 0<=step<=count:raise Blocked('financial_state_multiplicity')
            if kind=='range':
                if len(data)!=26*32 or word(data,2)!=96 or word(data,3)!=22:raise Blocked('financial_range_state_width')
                values=[word(data,i) for i in range(4,26)];valued=None
            else:
                if word(data,2) not in (0,1):raise Blocked('financial_valuation_flag')
                valued=bool(word(data,2));packed=dynamic(data,3,4);width=51 if valued else 30
                if len(packed)!=width*16:raise Blocked('financial_cohort_state_width')
                values=[int.from_bytes(packed[i*16:i*16+16],'big',signed=True) for i in range(width)]
            states[step,phase]={'values':values,'valued':valued};events.append((step,'after' if phase else 'before'))
    wanted=[(step,event) for step in range(1,count+1) for event in ('before','action','after')]
    if kind=='range':wanted=[(0,'before'),*wanted]
    if events!=wanted:raise Blocked('financial_event_order_incomplete')
    return states,actions,emitter


def comparison(differences,step,field,actual,wanted):
    if type(actual) is not type(wanted) or actual!=wanted:
        differences.append({'step':step,'field':field,'observed':actual,'expected':wanted})


def range_values(state):
    price=state['sqrt_price_units']
    if price['d']!=1:raise Blocked('financial_price_not_representable')
    return [1,price['n'],state['active_liquidity'],state['direction_code'],
        *[state[group][asset] for group in ('reserves','fees') for asset in ('X','Y')],
        *[state['credits'][actor][asset] for actor in ('A','B') for asset in ('X','Y')],
        *[state['wallets'][actor][asset] for actor in ('A','B','T') for asset in ('X','Y')],
        state['custody']['X'],state['custody']['Y'],30000,30000]


def range_input(action):
    operation=action['operation'];arguments=action['arguments']
    if operation=='initialize':signature='bootstrap()';values=[]
    elif operation=='move':
        from fractions import Fraction
        target=Fraction(arguments['target'])*10**6
        if target.denominator!=1:raise Blocked('financial_target_not_representable')
        signature='move(uint256,uint256,uint256)';values=[int(target),arguments['gross'],arguments['min_out']]
    else:signature='claim(uint256,uint256)';values=[0 if arguments['asset']=='X' else 1,arguments['amount']]
    return (keccak(signature.encode())[:4]+b''.join(value.to_bytes(32,'big') for value in values)).hex()


def sequence(states,actions,operations,units,checks,*,stored_width):
    def state(values):return {f'f{index:02}':value for index,value in enumerate(values[:stored_width])}
    first=states[1,0]['values'];document={'schema':1,'initial':state(first),'steps':[]}
    for index,operation in enumerate(operations,1):
        document['steps'].append({'id':index,'operation':operation,'committed':actions[index]['committed'],
            'before':state(states[index,0]['values']),'after':state(states[index,1]['values'])})
    policy={'schema':1,'operations':sorted(set(operations)),
        'domains':[{'path':[f'f{i:02}'],'unit':units[i],'min':-10**30 if units[i] in ('quote-unit','position-unit') else 0,'max':10**30}
            for i in range(stored_width)],'conservation':checks}
    raw=json.dumps(document,sort_keys=True,separators=(',',':')).encode()
    reviewed=json.dumps(policy,sort_keys=True,separators=(',',':')).encode()
    return sequence_properties.verify(raw,reviewed,sha256(raw).hexdigest())


def linear(name,unit,constant,terms):
    return {'id':name,'unit':unit,'expected':constant,
        'terms':[{'path':[f'f{index:02}'],'coefficient':coefficient} for index,coefficient in terms]}


def inspect_range(tool,frozen):
    count=len(frozen['actions']);states,actions,emitter=observed(tool,'range',count);differences=[]
    initial=[0]*12+[10000]*6+[0,0,30000,30000]
    comparison(differences,0,'initial_state',states[0,0]['values'],initial)
    identities={'A':actions[1]['actor'],'T':actions[2]['actor'],'B':actions[13]['actor']}
    if len(set(identities.values()))!=3:raise Blocked('financial_actor_alias')
    for step,(action,record) in enumerate(zip(frozen['actions'],frozen['states'],strict=True),1):
        before=initial if record['before'] is None else range_values(record['before'])
        after=range_values(record['after']);row=actions[step]
        actor='A' if action['operation']=='initialize' else 'T' if action['operation']=='move' else action['arguments']['actor']
        comparison(differences,step,'actor',row['actor'],identities[actor])
        comparison(differences,step,'input',row['input'],range_input(action))
        comparison(differences,step,'committed',row['committed'],record['result']['accepted'])
        comparison(differences,step,'before',states[step,0]['values'],before)
        comparison(differences,step,'after',states[step,1]['values'],after)
        if row['committed']:comparison(differences,step,'returned',row['returned'],'')
        elif not row['returned']:differences.append({'step':step,'field':'missing_rejection_data'})
    checks=[];units=['status','sqrt-price-unit','liquidity-unit','status']+['asset-x' if i%2==0 else 'asset-y' for i in range(4,22)]
    for name,offset in (('x',0),('y',1)):
        checks.extend([linear(name+'-total','asset-'+name,30000,[(i+offset,1) for i in (12,14,16,18)]),
            linear(name+'-custody','asset-'+name,0,[(4+offset,1),(6+offset,1),(18+offset,-1)]),
            linear(name+'-credits','asset-'+name,0,[(8+offset,1),(10+offset,1),(6+offset,-1)])])
    verified_sequence=sequence(states,actions,[row['operation'] for row in frozen['actions']],units,checks,stored_width=22)
    return {'schema':1,'status':'verified' if not differences and verified_sequence['status']=='satisfied' else 'mismatch',
        'transitions':count,'state_snapshots':len(states),'financial_scalar_comparisons':2*count*22+22,
        'differences':differences,'sequence_properties':verified_sequence,'raw_log_sha256':sha256(tool['stdout'].encode()).hexdigest(),
        'limitations':['All 22 documented financial fields and action data; token allowance mapping is not captured.',
            'Fixed ranges and supplied targets; no source equivalence, arbitrary ticks, hooks or deployed assurance.']}


def signed(value):return value['positive']-value['negative']


def cohort_values(snapshot,initial,withdrawn,marks):
    state=snapshot['state'];q=initial['positions']
    values=[*initial['cash'],initial['insurance'],*[signed(value) for account in q for value in account],
        state['insurance'],state['keeper_cash'],signed(state['funding_counterparty_cash']),
        signed(state['realized_counterparty_cash']),state['initial_total']]
    for index,account in enumerate(state['accounts']):
        values.extend([account['active'],signed(account['cash']),*[signed(value) for value in account['quantity']],
            *account['entry'],signed(account['funding_paid']),account['debt'],withdrawn[index]])
    if snapshot['valuation'] is not None:
        values.extend(marks)
        for valuation in snapshot['valuation']:
            values.extend([*[signed(value) for value in valuation['instrument_pnl']],signed(valuation['pnl']),
                signed(valuation['equity']),*valuation['instrument_notional'],valuation['gross'],valuation['maintenance'],valuation['healthy']])
        values.append(signed(snapshot['reconciliation_total']))
    return values


def inspect_cohort(tool,scenario,inputs):
    count=len(scenario['actions']);states,actions,emitter=observed(tool,'cohort',count);differences=[];withdrawn=[0,0]
    for step,(record,payload) in enumerate(zip(scenario['actions'],inputs,strict=True),1):
        marks=record['input']['marks'];row=actions[step]
        expected=cohort_values(record['before'],scenario['initial'],withdrawn,marks)
        comparison(differences,step,'before',states[step,0]['values'],expected)
        comparison(differences,step,'before_valued',states[step,0]['valued'],record['before']['valuation'] is not None)
        comparison(differences,step,'input',row['input'],payload)
        comparison(differences,step,'actor',row['actor'],emitter.removeprefix('0x'))
        comparison(differences,step,'committed',row['committed'],bool(record['accepted']))
        if record['accepted'] and record['input']['kind']=='withdraw':withdrawn[record['input']['account']]+=record['input']['amount']
        expected=cohort_values(record['after'],scenario['initial'],withdrawn,marks)
        comparison(differences,step,'after',states[step,1]['values'],expected)
        comparison(differences,step,'after_valued',states[step,1]['valued'],record['after']['valuation'] is not None)
        if row['committed']:comparison(differences,step,'returned',row['returned'],'')
        elif not row['returned'] and record['reason']!='bad_dimensions':
            differences.append({'step':step,'field':'missing_rejection_data'})
    units=['quote-unit']*30
    for index in (3,4,5,6,14,15,23,24):units[index]='position-unit'
    for index in (12,21):units[index]='status'
    for index in (16,17,25,26):units[index]='price-unit'
    checks=[linear('cohort-conservation','quote-unit',sum(scenario['initial']['cash'])+scenario['initial']['insurance'],
        [(index,1) for index in (7,8,9,10,13,20,22,29)]+[(19,-1),(28,-1)])]
    verified_sequence=sequence(states,actions,[row['input']['kind'] for row in scenario['actions']],units,checks,stored_width=30)
    return {'schema':1,'status':'verified' if not differences and verified_sequence['status']=='satisfied' else 'mismatch',
        'transitions':count,'state_snapshots':len(states),'differences':differences,'sequence_properties':verified_sequence,
        'raw_log_sha256':sha256(tool['stdout'].encode()).hexdigest(),
        'limitations':['Stored fields, supplied marks and derived metrics only; no external assets, authorization or price authenticity.',
            'Short fixed-array input is ABI rejection, not a dynamic-array implementation branch.']}
