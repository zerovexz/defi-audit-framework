"""Finite ImmutableOwner candidate experiment; separate immutable approvals and pointers."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'),str(ROOT/'tools')]
from advanced_acceptances import binding
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
from solana_native_graph import verify_graph
from token_base_evidence import AUTHORITY,OTHER,PAYER,LAMPORTS,packed_mint,packed_account
from solana_native_evidence import ALPHABET

BASE = ROOT/'research/integrated-assessment-v1/solana/token2022-execution'
PROGRAM_TEXT = 'TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb'
value = 0
for symbol in PROGRAM_TEXT:
    value = value*58+ALPHABET.index(symbol)
PROGRAM = value.to_bytes(32,'big').hex()
MINT,SOURCE,DESTINATION,MUTABLE,WRONG = [(bytes([n])*32).hex() for n in (61,62,63,64,65)]
HOST_INPUTS = ('fixtures/advanced-token-base/harness.rs','fixtures/solana-native/Cargo.toml',
    'fixtures/solana-native/Cargo.lock','tools/locks/solana-native-linux.json',
    'tools/build_integrated_token2022.sh','tools/integrated_token2022.py')


def reference():
    setup = [{'id':name,'key':key,'owner':owner,'lamports':LAMPORTS,'data_size':size}
        for name,key,owner,size in (('authority',AUTHORITY,'00'*32,0),('other',OTHER,'00'*32,0),
            ('mint',MINT,PROGRAM,82),('source',SOURCE,PROGRAM,170),('destination',DESTINATION,PROGRAM,165),
            ('mutable',MUTABLE,PROGRAM,165),('wrong-owner',WRONG,'00'*32,165))]
    snapshots = [{'address':PAYER,'exists':True,'owner':'00'*32,'lamports':10**9,'executable':False,'data':''}]
    snapshots += [{'address':a['key'],'exists':True,'owner':a['owner'],'lamports':a['lamports'],
                   'executable':False,'data':bytes(a['data_size']).hex()} for a in setup]
    by_key = {r['address']:r for r in snapshots}
    transactions,expected = [],[]
    def meta(key,writable=False,signer=False):
        return {'key':key,'writable':writable,'signer':signer}
    def instruction(data,*accounts):
        return {'data':data.hex(),'accounts':list(accounts)}
    def add(ident,instructions,signers=(),updates=None,kind=None,code=None,index=0,close=None):
        before = deepcopy(snapshots)
        transaction = {'id':ident,'instructions':instructions,'signers':list(signers)}
        transactions.append(transaction)
        fee = 5000*(1+len(set(signers)))
        by_key[PAYER]['lamports'] -= fee
        if kind is None:
            for key,data in (updates or {}).items():
                by_key[key]['data'] = data
            if close:
                source,destination = close
                by_key[destination]['lamports'] += by_key[source]['lamports']
                by_key[source].update(exists=False,owner=None,lamports=0,executable=False,data=None)
        outcome = {'status':'committed' if kind is None else 'rejected','fee':fee}
        if kind:
            outcome.update(kind=kind,code=code,index=index)
        expected.append({'scenario':'immutable-owner','id':ident,'program':PROGRAM,'before':before,
                         'after_simulation':before,'after':deepcopy(snapshots),'simulation':outcome,'result':outcome})
    def account(owner,amount,extension=False):
        return packed_account(MINT,owner,amount)+('0207000000' if extension else '')
    def transfer(amount,who=AUTHORITY,signer=True,source=SOURCE,destination=DESTINATION):
        return instruction(b'\x0c'+amount.to_bytes(8,'little')+b'\x06',meta(source,True),meta(MINT),
                           meta(destination,True),meta(who,signer=signer))
    def set_owner(key,who,new):
        return instruction(b'\x06\x02\x01'+bytes.fromhex(new),meta(key,True),meta(who,signer=True))
    init = lambda key,owner:instruction(b'\x12'+bytes.fromhex(owner),meta(key,True),meta(MINT))
    add('initialize',[instruction(b'\x14\x06'+bytes.fromhex(AUTHORITY)+b'\0',meta(MINT,True)),
        instruction(b'\x16',meta(SOURCE,True)),init(SOURCE,AUTHORITY),init(DESTINATION,OTHER),init(MUTABLE,AUTHORITY)],
        updates={MINT:packed_mint(0),SOURCE:account(AUTHORITY,0,True),DESTINATION:account(OTHER,0),MUTABLE:account(AUTHORITY,0)})
    add('wrong-program-owner',[init(WRONG,AUTHORITY)],kind='IncorrectProgramId')
    add('mint',[instruction(b'\x07'+(1000).to_bytes(8,'little'),meta(MINT,True),meta(SOURCE,True),meta(AUTHORITY,signer=True))],
        [11],updates={MINT:packed_mint(1000),SOURCE:account(AUTHORITY,1000,True)})
    add('immutable-owner-change-rejected',[set_owner(SOURCE,AUTHORITY,OTHER)],[11],kind='custom',code=34)
    add('mutable-owner-change-control',[set_owner(MUTABLE,AUTHORITY,OTHER)],[11],updates={MUTABLE:account(OTHER,0)})
    add('wrong-current-authority',[transfer(1,who=OTHER)],[12],kind='custom',code=4)
    add('missing-signature',[transfer(1,signer=False)],kind='MissingRequiredSignature')
    add('transfer',[transfer(250)],[11],updates={SOURCE:account(AUTHORITY,750,True),DESTINATION:account(OTHER,250)})
    add('transfer-then-immutable-failure-rollback',[transfer(100),set_owner(SOURCE,AUTHORITY,OTHER)],
        [11],kind='custom',code=34,index=1)
    add('recovery-after-failure',[transfer(17)],[11],updates={SOURCE:account(AUTHORITY,733,True),DESTINATION:account(OTHER,267)})
    add('burn',[instruction(b'\x08'+(67).to_bytes(8,'little'),meta(DESTINATION,True),meta(MINT,True),meta(OTHER,signer=True))],
        [12],updates={MINT:packed_mint(933),DESTINATION:account(OTHER,200)})
    add('drain',[transfer(200,who=OTHER,source=DESTINATION,destination=SOURCE)],[12],
        updates={SOURCE:account(AUTHORITY,933,True),DESTINATION:account(OTHER,0)})
    close = lambda key,who:instruction(b'\x09',meta(key,True),meta(who,True,True),meta(who,signer=True))
    add('close-empty',[close(DESTINATION,OTHER)],[12],close=(DESTINATION,OTHER))
    add('close-nonzero-immutable-rejected',[close(SOURCE,AUTHORITY)],[11],kind='custom',code=11)
    add('burn-remaining',[instruction(b'\x08'+(933).to_bytes(8,'little'),meta(SOURCE,True),meta(MINT,True),meta(AUTHORITY,signer=True))],
        [11],updates={MINT:packed_mint(0),SOURCE:account(AUTHORITY,0,True)})
    add('close-empty-immutable',[close(SOURCE,AUTHORITY)],[11],close=(SOURCE,AUTHORITY))
    return {'schema':1,'scenarios':[{'id':'immutable-owner','accounts':setup,'transactions':transactions}]},expected


def freeze():
    cases,expected = reference()
    put(BASE/'cases.json',encoded(cases))
    put(BASE/'freeze.json',encoded({'schema':1,'expected':expected,
        'cases':binding((BASE/'cases.json').relative_to(ROOT).as_posix()),'reference_source':binding('tools/integrated_token2022.py'),
        'interface':binding('research/integrated-assessment-v1/solana/spl-token-2022-interface/provenance.json'),
        'limits':['ImmutableOwner and base lifecycle only; explicit retained ELF source/build linkage unresolved.',
                  'Same-VM recovery; no process restart, other extension or generic Anchor compatibility.']}))
    return {'transactions':len(expected),'candidate_only':True}


def stage_host(jail):
    for name in ('Cargo.toml','Cargo.lock'):
        (jail/'app'/name).write_bytes((ROOT/'fixtures/solana-native'/name).read_bytes())
    original = (ROOT/'fixtures/advanced-token-base/harness.rs').read_text(encoding='utf-8')
    old = 'TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA'
    if original.count(old) != 1:
        raise Blocked('token2022_observer_translation_scope')
    (jail/'app/src/main.rs').write_text(original.replace(old,PROGRAM_TEXT),encoding='utf-8')
    (jail/'graph.json').write_bytes((ROOT/'tools/locks/solana-native-linux.json').read_bytes())


def publish_host(path):
    raw = path.read_bytes()
    if raw[:6] != b'\x7fELF\x02\x01':
        raise Blocked('token2022_observer_elf')
    inputs = {p:binding(p) for p in HOST_INPUTS}
    identity = sha256(encoded(inputs)).hexdigest()
    directory = ROOT/'runs/integrated-token2022-host'/identity
    put(directory/'observer',raw)
    put(directory/'build.json',encoded({'schema':1,'inputs':inputs,
        'translation':'Existing independently authored input-only observer, single explicit program-ID substitution.',
        'binary':binding((directory/'observer').relative_to(ROOT).as_posix())}))
    put(BASE/'host.json',encoded({'build':binding((directory/'build.json').relative_to(ROOT).as_posix())}))
    return {'bytes':len(raw)}


def prepare():
    host_marker = json.loads((BASE/'host.json').read_bytes())
    host = json.loads((ROOT/host_marker['build']['path']).read_bytes())
    for path,item in host['inputs'].items():
        if binding(path) != item:
            raise Blocked('token2022_host_changed')
    value = {'schema':1,'host_build':host_marker['build'],'bindings':{'observer':host['binary'],
        'program':binding('research/advanced-program/solana/token-candidates/spl_token_2022-11.0.0.so'),
        'cases':binding((BASE/'cases.json').relative_to(ROOT).as_posix())},
        'frozen':binding((BASE/'freeze.json').relative_to(ROOT).as_posix()),
        'inputs':{p:binding(p) for p in ('tools/integrated_token2022.py','tools/run_integrated_token2022.sh','tools/token_base_worker.py')},
        'authorization':'Explicit local educational candidate measurement, no generic token compatibility promotion.',
        'program_id':PROGRAM,'loader':'BPFLoader2111111111111111111111111111111111'}
    put(BASE/'approval.json',encoded(value))
    return {'approval_sha256':sha256(encoded(value)).hexdigest()}


def approval(pin=None):
    raw = (BASE/'approval.json').read_bytes()
    if pin and sha256(raw).hexdigest() != pin:
        raise Blocked('token2022_approval_changed')
    value = json.loads(raw)
    for item in [*value['bindings'].values(),*value['inputs'].values(),value['frozen'],value['host_build']]:
        if binding(item['path']) != item:
            raise Blocked('token2022_approved_input_changed')
    return value,sha256(raw).hexdigest()


def stage(jail,pin):
    approved,_ = approval(pin)
    for key,target in (('observer','bin/observer'),('program','program.so'),('cases','cases.json')):
        (jail/target).write_bytes((ROOT/approved['bindings'][key]['path']).read_bytes())
        (jail/target).chmod(0o555 if key == 'observer' else 0o444)
    (jail/'binding.json').write_bytes(encoded(approved));(jail/'binding.json').chmod(0o444)


def grade(text,expected):
    rows = [json.loads(line) for line in text.splitlines()]
    if [r['id'] for r in rows] != [r['id'] for r in expected]:
        raise Blocked('token2022_complete_transaction_set')
    differences,comparisons = [],0
    for row,target in zip(rows,expected,strict=True):
        for field in ('scenario','id','program','before','after_simulation','after'):
            comparisons += 1
            if encoded(row[field]) != encoded(target[field]):
                differences.append({'id':row['id'],'field':field,'actual':row[field],'expected':target[field]})
        for phase in ('simulation','result'):
            for field,wanted in target[phase].items():
                comparisons += 1
                if encoded(row[phase].get(field)) != encoded(wanted):
                    differences.append({'id':row['id'],'field':phase+'.'+field,'actual':row[phase].get(field),'expected':wanted})
            if type(row[phase].get('compute_units')) is not int or not 0 < row[phase]['compute_units'] <= 1400000:
                differences.append({'id':row['id'],'field':phase+'.compute_units'})
            if not any('Program '+PROGRAM_TEXT+' invoke [1]' in line for line in row[phase].get('logs',[])):
                differences.append({'id':row['id'],'field':phase+'.explicit_program_invocation'})
        if row['id'] == 'transfer-then-immutable-failure-rollback' and not any(
                'Program '+PROGRAM_TEXT+' success' in line for line in row['result']['logs']):
            differences.append({'id':row['id'],'field':'first_instruction_success_missing'})
    return {'schema':1,'status':'matched_candidate' if not differences else 'mismatch',
        'transactions':len(rows),'accepted':sum(r['result']['status'] == 'committed' for r in expected),
        'rejected':sum(r['result']['status'] == 'rejected' for r in expected),'snapshots':3*len(rows),
        'comparisons':comparisons,'differences':differences,'general_token2022_compatibility':False,
        'binary_source_equivalence':False,'candidate_only':True}


def execute():
    value,pin = approval()
    directory = ROOT/'runs/integrated-token2022'/uuid4().hex
    put(directory/'request.json',encoded({'approval':value,'sha256':pin}))
    linux = '/mnt/'+ROOT.as_posix()[0].lower()+ROOT.as_posix()[2:]
    child = subprocess.run(['wsl.exe','-d','Ubuntu-24.04','-u','root','--','/bin/bash',
        linux+'/tools/run_integrated_token2022.sh',pin],capture_output=True,timeout=100)
    put(directory/'stdout.json',child.stdout);put(directory/'stderr.log',child.stderr)
    result = {'schema':1,'status':'incomplete','exit_code':child.returncode}
    try:
        raw = json.loads(child.stdout)
        if child.returncode or child.stderr or raw['status'] != 'observed' or raw['stderr'] or raw['binding'] != value or not all(x is True for x in raw['containment'].values()):
            raise Blocked('token2022_runtime_incomplete')
        result.update(grade(raw['stdout'],json.loads((BASE/'freeze.json').read_bytes())['expected']))
    except (Blocked,ValueError,KeyError,TypeError) as error:
        result['reason'] = str(error)
    put(directory/'grade.json',encoded(result))
    put(BASE/'latest.json',encoded({'grade':binding((directory/'grade.json').relative_to(ROOT).as_posix()),
                                  'stdout':binding((directory/'stdout.json').relative_to(ROOT).as_posix())}))
    return {k:v for k,v in result.items() if k != 'differences'} | {'differences':len(result.get('differences',[]))}


if __name__ == '__main__':
    action,*args = sys.argv[1:]
    if action == 'stage-host':stage_host(Path(args[0]))
    elif action == 'stage':stage(Path(args[0]),args[1])
    elif action == 'verify-host':verify_graph(json.loads(Path(args[0]).read_bytes()),json.load(sys.stdin))
    else:
        print(json.dumps({'freeze':freeze,'prepare':prepare,'publish-host':lambda:publish_host(Path(args[0])),
                          '--execute-approved':execute}[action]()))
