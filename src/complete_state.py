"""Grade an explicitly supplied full-state ABI against independently pinned expectations."""
from hashlib import sha256
import json

from advanced_financial_evidence import logs, word
from ethereum_hash import keccak
from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields

FRAME = '0x'+keccak(b'Frame(uint256,bool,uint256[16])').hex()
CALL = '0x'+keccak(b'Call(uint256,uint256,uint256,uint256,uint256,bool,bytes)').hex()


def read(root, path, pin):
    if type(pin) is not str or len(pin) != 64:
        raise Blocked('complete_state_pin_required')
    raw = bounded_read(local_path(root,path),256*1024)
    if sha256(raw).hexdigest() != pin:
        raise Blocked('complete_state_reference_changed')
    value = json.loads(raw,object_pairs_hook=unique_fields)
    if (type(value) is not dict or not {'schema','initial','actions'} <= value.keys()
            or type(value['schema']) is not int or value['schema'] != 1):
        raise Blocked('complete_state_reference_schema')
    vector(value['initial'],16)
    if type(value['actions']) is not list or not 1 <= len(value['actions']) <= 96:
        raise Blocked('complete_state_action_bound')
    previous = value['initial']
    for i,row in enumerate(value['actions'],1):
        if type(row) is not dict or set(row) != {'id','arguments','accepted','before','after'}:
            raise Blocked('complete_state_step_schema')
        if type(row['id']) is not int or row['id'] != i or type(row['accepted']) is not bool:
            raise Blocked('complete_state_step_identity')
        vector(row['arguments'],4);vector(row['before'],16);vector(row['after'],16)
        if row['before'] != previous or (not row['accepted'] and row['before'] != row['after']):
            raise Blocked('complete_state_reference_inconsistent')
        previous = row['after']
    return value


def vector(value, width):
    if type(value) is not list or len(value) != width or any(type(x) is not int or not 0 <= x < 2**256 for x in value):
        raise Blocked('complete_state_vector_domain')


def grade(tool, reference):
    states, calls, events, emitters = {}, {}, [], set()
    for row in logs(tool):
        if row['topics'] not in ([FRAME],[CALL]):
            continue
        emitters.add(row['address'])
        raw = bytes.fromhex(row['data'].removeprefix('0x'))
        step = word(raw,0)
        if row['topics'] == [FRAME]:
            phase = word(raw,1)
            if len(raw) != 18*32 or phase not in (0,1) or (step,phase) in states:
                raise Blocked('complete_state_frame_invalid')
            states[step,phase] = [word(raw,j) for j in range(2,18)]
            events.append((step,'after' if phase else 'before'))
        else:
            if step in calls or word(raw,5) not in (0,1) or word(raw,6) != 7*32:
                raise Blocked('complete_state_call_invalid')
            size = word(raw,7)
            end = 8*32+size
            if size > 4096 or len(raw) != 8*32+ceil32(size) or any(raw[end:]):
                raise Blocked('complete_state_return_encoding')
            calls[step] = {'arguments':[word(raw,j) for j in range(1,5)],
                           'accepted':bool(word(raw,5)),'returned':raw[8*32:end].hex()}
            events.append((step,'call'))
    count = len(reference['actions'])
    expected_order = [(0,'before')]+[(i,p) for i in range(1,count+1) for p in ('before','call','after')]
    if events != expected_order or len(emitters) != 1:
        raise Blocked('complete_state_trace_missing_or_ambiguous')
    # Altered call inputs or discontinuous snapshots invalidate observation attribution.
    previous = states[0,0]
    for target in reference['actions']:
        step = target['id']
        if calls[step]['arguments'] != target['arguments'] or states[step,0] != previous:
            raise Blocked('complete_state_observer_input_or_continuity')
        if not calls[step]['accepted'] and states[step,0] != states[step,1]:
            raise Blocked('complete_state_observer_revert_inconsistent')
        previous = states[step,1]
    differences = []
    if states[0,0] != reference['initial']:
        differences.append({'step':0,'field':'initial','actual':states[0,0],'expected':reference['initial']})
    for target in reference['actions']:
        step = target['id']
        for field,actual in (('before',states[step,0]),('after',states[step,1]),
                             ('accepted',calls[step]['accepted'])):
            if type(actual) is not type(target[field]) or actual != target[field]:
                differences.append({'step':step,'field':field,'arguments':target['arguments'],
                                    'actual':actual,'expected':target[field]})
        if calls[step]['accepted'] and calls[step]['returned']:
            differences.append({'step':step,'field':'return_value','actual':calls[step]['returned'],'expected':''})
    return {'schema':1,'status':'source_discrepancy' if differences else 'matched',
        'actions':count,'snapshots':len(states),'state_field_comparisons':len(states)*16,
        'accepted':sum(row['accepted'] for row in calls.values()),'differences':differences,
        'raw_sha256':sha256(tool['stdout'].encode()).hexdigest(),
        'meaning':'Complete16-field finite trace compared with the supplied independent policy; source authenticity relies on existing approved runner.'}


def ceil32(value):
    return (value+31)//32*32
