"""Independently derive and grade internal-unit ledger state, fees and SVM observations."""
from copy import deepcopy
from hashlib import sha256, sha512
import json
import math

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields
import solana_native

CONTAINMENT = {'unprivileged_pid_namespace','no_inherited_environment','host_paths_hidden',
    'immutable_input','scratch_writable','egress_denied','limits'}
LIMIT = 2**64-1


def public_key(seed):
    """RFC 8032 Edwards arithmetic, independently of the Rust observer's keypair library."""
    prime = 2**255-19
    curve = -121665 * pow(121666, -1, prime) % prime
    y = 4 * pow(5,-1,prime) % prime
    square = (y*y-1)*pow(curve*y*y+1,-1,prime) % prime
    x = pow(square,(prime+3)//8,prime)
    if x*x % prime != square:
        x = x * pow(2,(prime-1)//4,prime) % prime
    if x & 1:
        x = prime-x

    def add(left,right):
        a,b = left; c,d = right
        product = curve*a*b*c*d % prime
        return ((a*d+b*c)*pow(1+product,-1,prime) % prime,
                (b*d+a*c)*pow(1-product,-1,prime) % prime)

    scalar = bytearray(sha512(bytes([seed])*32).digest()[:32])
    scalar[0] &= 248; scalar[31] = (scalar[31]&63)|64
    scalar = int.from_bytes(scalar,'little')
    result, point = (0,1),(x,y)
    while scalar:
        if scalar & 1:
            result = add(result,point)
        point = add(point,point)
        scalar >>= 1
    x,y = result
    return (y | ((x&1)<<255)).to_bytes(32,'little').hex()


KEYS = [public_key(n) for n in (7,11,12)] + [bytes([n])*32 for n in (21,22,42)]
KEYS = [key.hex() if isinstance(key,bytes) else key for key in KEYS]
ALPHABET = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
native_value = 0
for symbol in 'NativeLoader1111111111111111111111111111111':
    native_value = native_value*58+ALPHABET.index(symbol)
NATIVE_OWNER = native_value.to_bytes(32,'big').hex()


def initial(case):
    state = [{'address':key,'owner':'00'*32,'lamports':1_000_000_000,'executable':False,'data':''} for key in KEYS[:3]]
    mode = case['mode']
    for i,key in enumerate(KEYS[3:5]):
        authority = KEYS[2] if mode == 'different-destination-authority' and i == 1 else KEYS[1]
        data = bytearray(b'LEDGER01' + bytes.fromhex(authority) + case['balances'][i].to_bytes(8,'little'))
        if mode == ('wrong-type' if i == 0 else 'destination-type'):
            data[0] = 0
        if mode == ('short-data' if i == 0 else 'destination-short'):
            data = data[:-1]
        if mode == 'long-data' and i == 0:
            data += b'\0'
        owner = bytes([99]*32).hex() if mode == ('wrong-owner' if i == 0 else 'destination-owner') else KEYS[5]
        state.append({'address':key,'owner':owner,'lamports':1_000_000_000,
            'executable':mode == ('executable' if i == 0 else 'destination-executable'),'data':data.hex()})
    state.append({'address':KEYS[5],'owner':NATIVE_OWNER,'lamports':1,'executable':True,'data':'00'})
    return state


def expected(case):
    if case['mode'] in ('executable','destination-executable'):
        return {'id':case['id'],'setup':{'status':'rejected',
            'account':KEYS[3 if case['mode'] == 'executable' else 4], 'error':'Instruction(IncorrectProgramId)'}}
    before = initial(case)
    after = deepcopy(before)
    fee = 5000 if case['mode'] == 'missing-signer' else 10000
    balances = case['balances'].copy()
    mode = case['mode']
    codes = {'missing-account':1,'extra-account':1,'bad-framing':2,'short-framing':2,'wrong-version':2,
        'missing-signer':3,'readonly':4,'destination-readonly':4,'alias':5,'wrong-owner':6,'destination-owner':6,
        'wrong-type':7,'destination-type':7,'short-data':7,'destination-short':7,'long-data':7,
        'executable':7,'destination-executable':7,'wrong-authority':8}
    failed, index = None, None
    for offset,amount in enumerate(case['amounts']):
        code = codes.get(mode)
        if code is None:
            code = 9 if amount == 0 else 10 if amount > balances[0] else 11 if amount+balances[1] > LIMIT else None
        if code is not None:
            failed,index = code,offset
            break
        balances[0] -= amount
        balances[1] += amount
    if failed is None:
        for i,balance in enumerate(balances):
            after[3+i]['data'] = before[3+i]['data'][:80] + balance.to_bytes(8,'little').hex()
    after[0]['lamports'] -= fee
    result = {'status':'committed' if failed is None else 'rejected','fee':fee,
        'compute_units':500*(len(case['amounts']) if failed is None else index+1)}
    if failed is not None:
        result.update(index=index,code=failed,kind='custom')
    simulation = deepcopy(result)
    if failed is None:
        simulation['post_accounts'] = [after[i] for i in (0,3,4)]
    return {'id':case['id'],'program':KEYS[5],'before':before,'after_simulation':before,
        'simulation':simulation,'result':result,'after':after}


def normalize(row):
    if type(row) is not dict:
        raise Blocked('solana_native_record_invalid')
    row = deepcopy(row)
    for phase in ('before','after_simulation','after'):
        if type(row.get(phase)) is list:
            row[phase] = sorted(row[phase], key=lambda x:json.dumps(x,sort_keys=True,allow_nan=False))
    if type(row.get('simulation')) is dict and type(row['simulation'].get('post_accounts')) is list:
        row['simulation']['post_accounts'] = sorted(row['simulation']['post_accounts'],key=lambda x:json.dumps(x,sort_keys=True,allow_nan=False))
    return row


def _grade(root, report, source, pin):
    entries, approval = solana_native.approve(root,source,pin)
    required_fields = {'schema','route','build','containment','cases_sha256','status','exit_code',
                       'stdout','stderr','wall_ms','timeout_seconds'}
    if type(report) is not dict or set(report) != required_fields:
        raise Blocked('solana_native_receipt_mismatch')
    build = report['build']
    directory = local_path(root,'runs/solana-native/' + pin)
    original = json.loads(bounded_read(directory / 'build.json',8192))
    if (json.dumps(build,sort_keys=True) != json.dumps(original,sort_keys=True)
            or sha256(bounded_read(directory / 'program',128 << 20)).hexdigest() != build['binary_sha256']):
        raise Blocked('solana_native_binary_mismatch')
    if (type(report['schema']) is not int or report['schema'] != 1 or report['route'] != 'native-builtin-educational'
            or report['status'] != 'observed' or type(report['exit_code']) is not int or report['exit_code'] != 0
            or report['stderr'] != '' or type(report['containment']) is not dict or set(report['containment']) != CONTAINMENT
            or any(value is not True for value in report['containment'].values())
            or build['manifest_sha256'] != pin or build['source'] != source
            or build['profile_sha256'] != solana_native.PROFILE_PIN
            or build['build_inputs'] != solana_native.pinned_profile(root)[0]
            or report['cases_sha256'] != approval['files']['cases.json']
            or type(report['timeout_seconds']) is not int or report['timeout_seconds'] != 12
            or type(report['wall_ms']) not in (int,float) or not math.isfinite(report['wall_ms']) or report['wall_ms'] < 0):
        raise Blocked('solana_native_receipt_mismatch')
    text = report['stdout']
    if type(text) is not str or not text.endswith('\n') or len(text.encode()) > 262144:
        raise Blocked('solana_native_transcript_invalid')
    rows = [solana_native.parse_json(line) for line in text.splitlines()]
    cases = solana_native.read_cases(entries['cases.json'])['cases']
    if (any(type(row) is not dict or type(row.get('id')) is not str for row in rows)
            or [row['id'] for row in rows] != [case['id'] for case in cases]):
        raise Blocked('solana_native_case_set_mismatch')
    differences = []
    for case,row in zip(cases,rows):
        target = normalize(expected(case))
        actual = normalize(row)
        # Canonical JSON preserves bool/int and rejects extra fields; identical dictionaries do not.
        for field in target:
            if json.dumps(actual.get(field),sort_keys=True) != json.dumps(target[field],sort_keys=True):
                differences.append({'case':case['id'],'field':field,'expected':target[field],'observed':actual.get(field)})
        if actual.keys() != target.keys():
            differences.append({'case':case['id'],'field':'record_fields'})
    return {'status':'verified' if not differences else 'mismatch','cases':len(cases),
        'matched_cases':len(cases)-len({row['case'] for row in differences}), 'differences':differences,
        'manifest_sha256':pin,'binary_sha256':build['binary_sha256'], 'profile_sha256':solana_native.PROFILE_PIN,
        'transcript_sha256':sha256(text.encode()).hexdigest(),
        'evidence_kind':'bounded_native_builtin_implementation',
        'admission_kind':approval['admission_kind'], 'review_registry_sha256':approval['review_registry_sha256'],
        'transaction_cases':sum(case['mode'] not in ('executable','destination-executable') for case in cases),
        'setup_rejection_cases':sum(case['mode'] in ('executable','destination-executable') for case in cases),
        'boundaries':['Internal account-data units, not lamports or SPL tokens.',
            'Executable account controls are rejected by LiteSVM setup; processor executable-flag branches are not exercised.',
            'Explicit reviewed educational source registry only. Local observer and build publication are trusted; transcript equality is not execution attestation.',
            'Native host Rust processor; no SBF, CPI, Anchor, Token-2022 or cluster equivalence.']}


def grade(root, report, source, pin):
    try:
        return _grade(root,report,source,pin)
    except Blocked:
        raise
    except (ValueError,TypeError,UnicodeError,RecursionError,OverflowError,KeyError,IndexError,AttributeError,OSError) as error:
        raise Blocked('solana_native_evidence_invalid') from error
