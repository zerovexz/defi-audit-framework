"""Recover complete allowlisted file objects from interrupted, concatenated JSON proposals."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from product_acceptance import put
from package_preparation import encoded

ALLOW={'adv-engine-status-implementation':{
    'research/advanced-program/engine-proposals/package_worker.py',
    'research/advanced-program/engine-proposals/curve_fee_worker.py','tests/test_advanced_engine_status.py'},
    'adv-quint-trace-implementation':{'tools/quint_trace_validation.py','tests/test_quint_trace_validation.py',
        'research/advanced-program/engine-proposals/phase26_engines.py'},
    'adv-crypto-relationships-implementation':{'tools/circom_relationships.py','tests/test_circom_proof_relationships.py',
        'research/advanced-program/engine-proposals/circom_proof_worker.py'},
    'adv-heldout-portfolio-author':{'research/advanced-program/evaluation/heldout-public.json',
        'research/advanced-program/evaluation/heldout-private.json','research/advanced-program/evaluation/label-explanation.md'},
    'adv-register-correction-engineering':{'src/requirement_register.py','tests/test_requirement_register.py'},
    'adv-stableswap-shock-implementation':{'assessments/advanced-stableswap/contracts/StablePool.sol'},
    'adv-bridge-direct-book-recorder':{'assessments/advanced-bridge-guards/contracts/Recorder.sol'}}
DESTINATIONS={'adv-register-correction-engineering':{
    'src/requirement_register.py':'research/advanced-program/engine-proposals/requirement_register.py',
    'tests/test_requirement_register.py':'research/advanced-program/engine-proposals/test_requirement_register.py'}}


def extract(name):
    if name not in ALLOW:raise Blocked('advanced_file_scope')
    base=ROOT/'research/omni-resumed';raw=(base/'responses'/(name+'.txt')).read_bytes()
    receipt=json.loads((base/'receipts'/(name+'.json')).read_bytes())
    if sha256(raw).hexdigest()!=receipt['response_sha256']:raise Blocked('advanced_response_changed')
    text=raw.decode();decoder=json.JSONDecoder();files={};rejected=[]
    for match in re.finditer(r'\{\s*"path"\s*:',text):
        try:
            row,end=decoder.raw_decode(text,match.start())
            if type(row) is not dict or set(row)!={'path','content'} or row['path'] not in ALLOW[name]:continue
            content=row['content']
            if type(content) is not str or len(content.encode())>131072:raise ValueError('file bound')
            if row['path'].endswith('.py'):ast.parse(content,filename=row['path'])
            elif row['path'].endswith('.json'):json.loads(content)
            if row['path'] in files and files[row['path']]['content']!=content:raise Blocked('conflicting_complete_proposed_files')
            files[row['path']]={'content':content,'offset':match.start(),'end':end}
        except (ValueError,SyntaxError) as error:rejected.append({'offset':match.start(),'reason':type(error).__name__})
    if not files:raise Blocked('no_complete_proposal_files')
    rows=[]
    for path,item in files.items():
        requested=path;path=DESTINATIONS.get(name,{}).get(path,path)
        data=item.pop('content').encode();put(ROOT/path,data)
        rows.append({'path':path,**({'requested_path':requested} if requested!=path else {}),
            'sha256':sha256(data).hexdigest(),**item})
    record={'schema':1,'assignment':name,'dispatch_status':receipt['status'],'response_sha256':receipt['response_sha256'],
        'status':'untrusted_complete_file_objects_only','files':rows,'rejected_fragments':rejected,
        'acceptance':'No execution, review acceptance, or dispatch completion inferred from syntactic file recovery.'}
    put(ROOT/'research/advanced-program/proposals'/(name+'-extracted.json'),encoded(record));return record


if __name__=='__main__':
    if len(sys.argv)!=2:raise Blocked('expected_advanced_assignment')
    print(json.dumps(extract(sys.argv[1])))
