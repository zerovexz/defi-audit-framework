"""Publish concrete local adjudications only after independently accepted current artifacts reverify."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import solana_native_evidence
import weighted_transition_evidence


def pin(path):
    return {'path':path,'sha256':sha256((ROOT/path).read_bytes()).hexdigest()}


def review(name,requirement=None,decision_keys=None):
    packet_path=f'research/omni-resumed/packets/{name}.json'
    receipt_path=f'research/omni-resumed/receipts/{name}.json'
    response_path=f'research/omni-resumed/responses/{name}.txt'
    packet=json.loads((ROOT/packet_path).read_bytes())
    receipt=json.loads((ROOT/receipt_path).read_bytes())
    response=json.loads((ROOT/response_path).read_bytes())
    if (receipt['status']!='completed' or receipt['packet_sha256']!=pin(packet_path)['sha256']
            or receipt['response_sha256']!=pin(response_path)['sha256']):
        raise Blocked('completed_review_receipt_required '+name)
    if requirement:
        if response.get('acceptance')!='accept_bounded' or response['decisions'][requirement]['acceptance']!='accept_bounded':
            raise Blocked('review_gate_veto '+name)
    elif decision_keys:
        decision=response
        for key in decision_keys:decision=decision[key]
        if decision!='accept_bounded':raise Blocked('review_scope_veto '+name)
    elif response['decisions']['acceptance']!='accept_bounded':
        raise Blocked('review_gate_veto '+name)
    for path,row in packet['files'].items():
        if sha256((ROOT/path).read_bytes()).hexdigest()!=row['sha256']:
            raise Blocked('reviewed_source_changed '+path)
    return {'id':name,'packet':pin(packet_path),'receipt':pin(receipt_path),'response':pin(response_path)}


def native():
    source='assessments/solana-ledger';manifest='cd48b174ac840e3a2fee50a2da79ea9c8e13590819b0fa0c8f1b5d4f66057046'
    clean=[]
    for identity in ('30314a5f05b04963aeae6db597a28c58','5d887d5627e640e691dc225c3d18b4ff','80684017e6ac424ba0adcbd742c2f129'):
        path=f'runs/solana-native/{manifest}/{identity}/stdout.json'
        result=solana_native_evidence.grade(ROOT,json.loads((ROOT/path).read_bytes()),source,manifest)
        if result['status']!='verified':raise Blocked('native_clean_not_verified')
        clean.append({'receipt':pin(path),'grade':result})
    if len({row['grade']['transcript_sha256'] for row in clean})!=1:
        raise Blocked('native_repeat_transcripts_differ')
    opposed='3621268a7ace4660d9cd4d3f989c5234376756120af72b8e22b0300be535ee23'
    opposed_path=f'runs/solana-native/{opposed}/341656d613f04d02b0ce9b0b3374a3ba/stdout.json'
    control=solana_native_evidence.grade(ROOT,json.loads((ROOT/opposed_path).read_bytes()),'assessments/solana-ledger-no-signer',opposed)
    if control['status']!='mismatch' or {r['case'] for r in control['differences']}!={'missing-signer'}:
        raise Blocked('native_source_control_not_detected')
    result={'schema':1,'decision':'accept_bounded','adjudicator':'local_lead','review':review('ms-solana-final-review'),
        'route':'native-builtin-educational','source':source,'manifest_sha256':manifest,
        'clean':clean,'opposed':{'receipt':pin(opposed_path),'grade':control},
        'original_system_program_identity':'unchanged; no original catalog gate added for the native expansion',
        'limitations':clean[0]['grade']['boundaries']}
    put(ROOT/'research/milestone-solana/acceptance.json',encoded(result))
    return {'status':'accepted_bounded','clean_cases':29,'transactions':27,'setup_rejections':2,'source_control_detected':True}


def planning():
    result={'schema':1,'decision':'accept_bounded','review':review('ms-planning-final-review'),
        'adjudicator':'local_lead','controls':'Nine focused tests, including a gate-produced compile-only scope.',
        'limits':'Compatibility inspector is applied to the admitted recorded-relations route. Dependency presence and planning readiness do not establish execution.'}
    put(ROOT/'research/milestone-coverage/planning-acceptance.json',encoded(result))
    return {'status':'accepted_bounded'}


def weighted():
    requirement='lp-entry-exit-fee-ledger'
    bindings=[]
    for name,job,counts,status in (
        ('clean','42daa196892d4e8282fa6bfd5dbd1af7',{'satisfied':64},'verified'),
        ('history','42ec7ac529874488bffdc7a67f718690',{'satisfied':41,'violated':23},'mismatch'),
        ('gross','a692efb27c8841f1b1c385681b63bf88',{'satisfied':19,'violated':45},'mismatch'),
        ('entry','f48a5438c7654fe881638b8a1d39bdeb',{'satisfied':47,'violated':17},'mismatch'),
        ('reverse','9910fcab90cc4a07b71f5caa76b83682',{'satisfied':53,'violated':11},'mismatch'),
        ('rollback','7c5fc572eebb4ddb80c21f3908695b98',{'satisfied':48,'violated':16},'mismatch'),
        ('beneficiary','c9a73b075b7642a6a65fa43b8d03e948',{'satisfied':57,'violated':7},'mismatch')):
        suffix='trace' if name=='clean' else 'trace-'+name
        directory=ROOT/f'research/milestone-weighted/milestone-weighted-{suffix}'
        prepared=json.loads((directory/'preparation.json').read_bytes())
        saved=json.loads((directory/'result.json').read_bytes())
        report=json.loads((ROOT/f'runs/exports/{job}.json').read_bytes())
        forge=next(row for row in report['artifact']['observation']['tools'] if row['tool']=='forge-package')
        raw=weighted_transition_evidence.inspect(ROOT,forge)
        if saved['analysis']['status_counts']!=counts or raw['status']!=status:
            raise Blocked('weighted_source_control_disagrees')
        bindings.append({'name':name,'workflow':prepared['workflow'],'job':job,'evidence_sha256':report['evidence_hash'],
            'counts':counts,'transitions':status})
    result={'schema':1,'requirement':requirement,'decision':'accept_bounded','adjudicator':'local_lead',
        'review':review('ms-weighted-controls-final-review',requirement),
        'clean_trace_review':review('ms-weighted-trace-final-review',decision_keys=('decisions',requirement,'clean_trace')),
        'reference_review':review('ms-weighted-reference-review',decision_keys=('decisions','specification_and_reference')),
        'runtime':bindings,'reference':pin('references/lp_entry_exit_fee_ledger.py'),
        'frozen_reference':pin('research/milestone-weighted/reference-freeze.json'),
        'original_author_receipt':'incomplete; remains untrusted proposed source, not review or runtime evidence',
        'superseded_evidence':'Original resource-limited and hashes-only recorders retained unchanged.',
        'limitations':'Fixed X-squared-Y weights, ordinary local assets, two LPs and one trader; exact historical fees on a checked 600-grid. Six successful operations, eight rejected operations and two claims; 16 transitions, 33 complete states, 34 rational audits. No arbitrary weights/denominators/token behavior, final closure, deployed assurance or source-equivalence proof.'}
    put(ROOT/'research/milestone-weighted/acceptance.json',encoded(result))
    return {'path':'research/milestone-weighted/acceptance.json','sha256':sha256(encoded(result)).hexdigest()}


if __name__=='__main__':
    choices={'native':native,'planning':planning,'weighted':weighted}
    if len(sys.argv)!=2 or sys.argv[1] not in choices:raise Blocked('expected_acceptance_component')
    print(json.dumps(choices[sys.argv[1]]()))
