"""Independently inspect lossless financial state, actual action data and rational fee evidence."""
from copy import deepcopy
from hashlib import sha256
import json
from types import ModuleType

from ethereum_hash import keccak
from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields

REFERENCE_PIN = 'f86b40fdd694b5b2655969065c9d54e5860481e387f5a6d8d6203df37e7fcf01'
STATE = '0x'+keccak(b'State(uint256,bool,bytes)').hex()
ACTION = '0x'+keccak(b'Action(uint256,address,bytes,bool,bytes)').hex()
AUDIT = '0x'+keccak(b'Reconciliation(uint256,uint256,bytes)').hex()
SCALE = 600
MAX = 2**64-1


def word(data,index):
    if index*32+32>len(data):
        raise Blocked('weighted_abi_word_missing')
    return int.from_bytes(data[index*32:index*32+32],'big')


def dynamic(data,index):
    offset=word(data,index)
    if offset%32 or offset+32>len(data):
        raise Blocked('weighted_abi_offset_invalid')
    size=int.from_bytes(data[offset:offset+32],'big')
    if offset+32+size>len(data):
        raise Blocked('weighted_abi_bytes_missing')
    return data[offset+32:offset+32+size]


def unpack(data):
    if len(data)!=1217 or data[0]!=1:
        raise Blocked('weighted_packed_state_invalid')
    addresses=[data[1+i*20:21+i*20].hex() for i in range(8)]
    values=[int.from_bytes(data[161+i*8:169+i*8],'big') for i in range(132)]
    if addresses[0]!=addresses[5] or len(set(addresses[1:]))!=7:
        raise Blocked('weighted_account_identity_invalid')
    return addresses,values


def reference(root):
    path='references/lp_entry_exit_fee_ledger.py'
    raw=bounded_read(local_path(root,path),32768)
    if sha256(raw).hexdigest()!=REFERENCE_PIN:
        raise Blocked('weighted_transition_reference_changed')
    model=ModuleType('independent_weighted_reference')
    exec(compile(raw,path,'exec'),model.__dict__)
    return model


def operations():
    return [
        ('A','bootstrap',{}), ('T','swap',dict(asset=0,gross=1000,min_out=0)),
        ('B','join',dict(q=100,dx=10990,dy=8280)), ('T','swap',dict(asset=1,gross=1000,min_out=0)),
        ('A','exit',dict(q=50)), ('T','swap',dict(asset=0,gross=600,min_out=0)),
        ('B','join',dict(q=0,dx=0,dy=0)), ('B','join',dict(q=1,dx=1,dy=1)),
        ('A','exit',dict(q=51)), ('T','swap',dict(asset=0,gross=100,min_out=MAX)),
        ('A','claim',dict(dx=13,dy=5)), ('T','swap',dict(asset=0,gross=31000,min_out=0)),
        ('A','claim',dict(dx=12,dy=5)), ('B','claim',dict(dx=4,dy=5)),
        ('A','claim',dict(dx=1,dy=0)), ('B','claim',dict(dx=1,dy=0))]


def state_values(pool,allowances):
    values=[*pool.reserve,*pool.vault,pool.supply,pool.shares['A'],pool.shares['B']]
    values += [int(value*SCALE) for value in pool.index]
    values += [int(value*SCALE) for actor in ('A','B') for value in pool.paid[actor]]
    values += [int(value*SCALE) for actor in ('A','B') for value in pool.credit[actor]]
    values += [SCALE,90000,90000]
    for asset in (0,1):
        values += [0,pool.wallet['A'][asset],pool.wallet['B'][asset],pool.wallet['T'][asset],
            pool.reserve[asset]+pool.vault[asset],0,0]
        values += [allowances[actor,asset] if actor in ('A','B','T') and spender==4 else 0
            for actor in ('recorder','A','B','T','pool','X','Y') for spender in range(7)]
    if len(values)!=132:
        raise Blocked('weighted_reference_state_width')
    return values


def calldata(operation,arguments):
    signatures={'bootstrap':'bootstrap()','join':'join(uint256,uint256,uint256)',
        'exit':'exit(uint256)','swap':'swap(uint256,uint256,uint256)','claim':'claim(uint256,uint256)'}
    keys={'bootstrap':(),'join':('q','dx','dy'),'exit':('q',),'swap':('asset','gross','min_out'),'claim':('dx','dy')}
    return keccak(signatures[operation].encode())[:4]+b''.join(arguments[key].to_bytes(32,'big') for key in keys[operation])


def audit_values(values,asset):
    base=20+asset*56
    balances=values[base:base+7]
    reserve,fees=values[asset],values[2+asset]
    index=values[7+asset]
    shares=[values[5],values[6]]
    paid=[values[9+asset],values[11+asset]]
    credit=[values[13+asset],values[15+asset]]
    valid=all(p<=index for p in paid)
    entitlement=[c+s*(index-p) for c,s,p in zip(credit,shares,paid)] if valid else [0,0]
    valid=valid and all(0<=n<=MAX for n in entitlement)
    wallets=sum(balances[1:4]);liability=sum(entitlement)
    valid=valid and balances[4]==reserve+fees and wallets+reserve+fees==values[18+asset]
    valid=valid and liability==fees*SCALE and balances[0]==balances[5]==balances[6]==0
    return [wallets,reserve,fees,balances[4],liability,SCALE,values[18+asset],int(valid)]


def inspect(root,tool):
    document=json.loads(tool['stdout'],object_pairs_hook=unique_fields)
    suite,=document.values()
    test=suite['test_results']['test_RecordObservations()']
    if test['status']!='Success':
        raise Blocked('weighted_runtime_incomplete')
    states,actions,audits={}, {},{}
    identity=None
    emitter=None
    for log in test['logs']:
        if log['topics'] not in ([STATE],[ACTION],[AUDIT]):
            continue
        if emitter is None:emitter=log['address'].removeprefix('0x').lower()
        if log['address'].removeprefix('0x').lower()!=emitter:
            raise Blocked('weighted_multiple_observers')
        data=bytes.fromhex(log['data'].removeprefix('0x'))
        step=word(data,0)
        if log['topics']==[STATE]:
            phase=word(data,1)
            if phase not in (0,1) or (step,phase) in states:
                raise Blocked('weighted_state_multiplicity')
            addresses,values=unpack(dynamic(data,2))
            if identity is None:identity=addresses
            if identity!=addresses or addresses[1]!=emitter:
                raise Blocked('weighted_observer_identity_changed')
            states[step,phase]=values
        elif log['topics']==[ACTION]:
            if step in actions or word(data,3) not in (0,1):
                raise Blocked('weighted_action_multiplicity')
            actions[step]=(f'{word(data,1):040x}',dynamic(data,2),bool(word(data,3)),dynamic(data,4))
        else:
            asset=word(data,1)
            if asset not in (0,1) or (step,asset) in audits:
                raise Blocked('weighted_audit_multiplicity')
            body=dynamic(data,2)
            if len(body)!=256:
                raise Blocked('weighted_rational_audit_invalid')
            audits[step,asset]=[word(body,i) for i in range(8)]
    if (set(states)!={(0,0),*((step,phase) for step in range(1,17) for phase in (0,1))}
            or set(actions)!=set(range(1,17)) or set(audits)!={(step,asset) for step in range(17) for asset in (0,1)}):
        raise Blocked('weighted_transition_evidence_incomplete')
    model=reference(root);pool=model.Pool()
    allowances={(actor,asset):MAX for actor in ('A','B','T') for asset in (0,1)}
    differences=[]
    def compare(step,field,actual,wanted):
        if actual!=wanted:differences.append({'step':step,'field':field,'observed':actual,'expected':wanted})
    compare(0,'financial_state',states[0,0],state_values(pool,allowances))
    for asset in (0,1):
        compare(0,'audit-'+str(asset),audits[0,asset],audit_values(states[0,0],asset))
    for step,(actor,operation,arguments) in enumerate(operations(),1):
        compare(step,'financial_before',states[step,0],state_values(pool,allowances))
        if step>1:compare(step,'continuity',states[step,0],states[step-1,1])
        expected_input=calldata(operation,arguments)
        outcome=True
        try:
            result=pool.apply(operation,**({} if operation=='bootstrap' else {'actor':actor}),**arguments)
        except model.Rejected:
            outcome=False;result=None
        if outcome:
            if operation=='bootstrap':
                for asset in (0,1):allowances[actor,asset]-=10000
            elif operation=='join':
                allowances[actor,0]-=arguments['dx'];allowances[actor,1]-=arguments['dy']
            elif operation=='swap':allowances[actor,arguments['asset']]-=arguments['gross']
        observed_actor,observed_input,committed,returned=actions[step]
        compare(step,'caller',observed_actor,identity[{'A':2,'B':3,'T':4}[actor]])
        compare(step,'calldata',observed_input.hex(),expected_input.hex())
        compare(step,'committed',committed,outcome)
        if outcome:
            returned_values=(result[0],) if operation=='swap' else result if isinstance(result,tuple) else (result,)
            wanted=b''.join(value.to_bytes(32,'big') for value in returned_values)
            compare(step,'return_data',returned.hex(),wanted.hex())
        elif not returned:
            differences.append({'step':step,'field':'missing_revert_data'})
        compare(step,'financial_after',states[step,1],state_values(pool,allowances))
        if not committed:compare(step,'rejection_state',states[step,1],states[step,0])
        for asset in (0,1):
            compare(step,'audit-'+str(asset),audits[step,asset],audit_values(states[step,1],asset))
        if committed and operation=='swap':
            before,after=states[step,0],states[step,1]
            oldk=before[0]**2*before[1]
            following=(after[0]**2*(after[1]-1) if arguments['asset']==0 else (after[0]-1)**2*after[1])
            compare(step,'integer_output_optimality',after[0]**2*after[1]>=oldk and following<oldk,True)
    return {'status':'verified' if not differences else 'mismatch','transitions':16,
        'state_snapshots':len(states),'rational_reconciliations':len(audits),'differences':differences,
        'reference_sha256':REFERENCE_PIN,'raw_log_sha256':sha256(tool['stdout'].encode()).hexdigest(),
        'boundaries':['Finite approved 2:1 pool and 600-grid fee representation.','Recorder is test instrumentation; production deployability is unestablished.']}
