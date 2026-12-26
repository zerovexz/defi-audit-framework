"""Grade loaded educational SBF observations without native compute or loader assumptions."""
from copy import deepcopy
from hashlib import sha256
import json

from foundation import Blocked
from solana_native_evidence import public_key

LIMIT=2**64-1
KEYS=[public_key(n) for n in (7,11,12)]+[(bytes([n])*32).hex() for n in (21,22,42)]


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def expected(case):
    """Policy expectations contain the five data accounts, never the loader account."""
    mode=case['mode']
    if mode in ('executable','destination-executable'):
        return {'id':case['id'],'setup':{'status':'rejected',
            'account':KEYS[3 if mode=='executable' else 4],'error':'Instruction(IncorrectProgramId)'}}
    before=[{'address':key,'owner':'00'*32,'lamports':10**9,'executable':False,'data':''} for key in KEYS[:3]]
    for index,key in enumerate(KEYS[3:5]):
        authority=KEYS[2] if mode=='different-destination-authority' and index==1 else KEYS[1]
        data=bytearray(b'LEDGER01'+bytes.fromhex(authority)+case['balances'][index].to_bytes(8,'little'))
        if mode==('wrong-type' if index==0 else 'destination-type'):data[0]=0
        if mode==('short-data' if index==0 else 'destination-short'):data=data[:-1]
        if mode=='long-data' and index==0:data+=b'\0'
        owner=(bytes([99])*32).hex() if mode==('wrong-owner' if index==0 else 'destination-owner') else KEYS[5]
        before.append({'address':key,'owner':owner,'lamports':10**9,'executable':False,'data':data.hex()})
    codes={'missing-account':1,'extra-account':1,'bad-framing':2,'short-framing':2,'wrong-version':2,
        'missing-signer':3,'readonly':4,'destination-readonly':4,'alias':5,'wrong-owner':6,'destination-owner':6,
        'wrong-type':7,'destination-type':7,'short-data':7,'destination-short':7,'long-data':7,'wrong-authority':8}
    balances=case['balances'].copy();failed=None;failure_index=None
    for index,amount in enumerate(case['amounts']):
        failed=codes.get(mode)
        if failed is None:failed=9 if amount==0 else 10 if amount>balances[0] else 11 if balances[1]+amount>LIMIT else None
        if failed is not None:failure_index=index;break
        balances[0]-=amount;balances[1]+=amount
    after=deepcopy(before)
    # LiteSVM's pinned fee policy charges 5000 lamports per required signature.
    fee=5000*(1 if mode=='missing-signer' else 2)
    after[0]['lamports']-=fee
    if failed is None:
        for index,balance in enumerate(balances):after[3+index]['data']=before[3+index]['data'][:80]+balance.to_bytes(8,'little').hex()
    result={'status':'committed' if failed is None else 'rejected','fee':fee}
    if failed is not None:result.update(index=failure_index,code=failed,kind='custom')
    simulation=deepcopy(result)
    if failed is None:simulation['post_accounts']=[after[i] for i in (0,3,4)]
    return {'id':case['id'],'program':KEYS[5],'before':before,'after_simulation':before,
        'simulation':simulation,'result':result,'after':after}


def normalized(row):
    row=deepcopy(row)
    for phase in ('before','after_simulation','after'):
        if type(row.get(phase)) is list:row[phase]=sorted(row[phase],key=canonical)
    if type(row.get('simulation')) is dict and type(row['simulation'].get('post_accounts')) is list:
        row['simulation']['post_accounts']=sorted(row['simulation']['post_accounts'],key=canonical)
    return row


def grade(transcript,frozen):
    if type(transcript) is not str or not transcript.endswith('\n') or len(transcript.encode())>262144:
        raise Blocked('sbf_transcript_incomplete')
    from package_gate import unique_fields
    rows=[json.loads(line,object_pairs_hook=unique_fields) for line in transcript.splitlines()]
    wanted=frozen['expected']
    if [row.get('id') for row in rows]!=[row['id'] for row in wanted]:raise Blocked('sbf_case_set_mismatch')
    differences=[];units=[]
    for row,target in zip(rows,wanted):
        actual=normalized(row);target=normalized(target)
        if 'setup' not in target:
            cu=[]
            for phase in ('simulation','result'):
                value=actual.get(phase,{}).pop('compute_units',None)
                if type(value) is not int or not 0<value<=1_400_000:
                    differences.append({'case':target['id'],'field':phase+'.compute_units','observed':value})
                cu.append(value)
            if cu[0]!=cu[1]:differences.append({'case':target['id'],'field':'simulation_compute_disagreement'})
            units.append({'id':target['id'],'simulation':cu[0],'execution':cu[1]})
        for field in target:
            if canonical(actual.get(field))!=canonical(target[field]):
                differences.append({'case':target['id'],'field':field,'expected':target[field],'observed':actual.get(field)})
        if actual.keys()!=target.keys():differences.append({'case':target['id'],'field':'record_fields'})
    return {'schema':1,'status':'verified' if not differences else 'mismatch','cases':len(rows),
        'matched_cases':len(rows)-len({d['case'] for d in differences}),'differences':differences,
        'compute_observations':units,'transcript_sha256':sha256(transcript.encode()).hexdigest(),
        'route':'sbf-elf-litesvm','boundaries':['Project-owned fixed account-data ledger; no SPL units.',
            'Compute consumption is observed and bounded, not predicted from the native builtin.',
            'Executable-account controls are setup rejections, not exercised SBF branches.',
            'No CPI, Anchor, token program, cluster, or production deployment equivalence.']}
