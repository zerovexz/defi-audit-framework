"""Freeze separate labels and compare tool-free, exact and retrieval-assisted interpretations."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
from milestone_packets import save
import educational_interpretation as exact

BASE=ROOT/'research/advanced-program/evaluation'


def freeze():
    public=json.loads((BASE/'heldout-public.json').read_bytes());private=json.loads((BASE/'heldout-private.json').read_bytes())
    if ([row['id'] for row in public['cases']]!=[row['id'] for row in private['labels']]
            or len(public['cases'])!=16 or len({row['id'] for row in private['labels']})!=16):raise Blocked('heldout_identity_set')
    if dict(Counter(row['judgment'] for row in private['labels']))!={'satisfied':4,'violated':4,'incorrect_specification':2,
        'missing_measurement':2,'unsupported':2,'inapplicable':2}:raise Blocked('heldout_required_classes')
    for row in public['cases']:
        if set(row)!={'id','policy','implementation','evidence','question'}:raise Blocked('heldout_public_fields')
    pins={path:sha256((BASE/path).read_bytes()).hexdigest() for path in ('heldout-public.json','heldout-private.json')}
    record={'schema':1,'bindings':pins,'cases':16,'labels_frozen_before_scoring':True,
        'author':'Independent Omni assignment adv-heldout-portfolio-author; incomplete dispatch preserved; complete case/label objects retained.',
        'evaluation_labels_sent_to_evaluators':False,'historical_incident_names_in_cases':False,
        'limitations':['Hypothetical public evidence, not runtime measurements.','Lead has custody of labels; no independent external custodian.',
            'Two credentials use the same supported model; author/evaluator sessions are separate, not provider-independent proofs.']}
    put(BASE/'freeze.json',encoded(record));return record


def documents():
    frozen=json.loads((BASE/'freeze.json').read_bytes())
    for file,pin in frozen['bindings'].items():
        if sha256((BASE/file).read_bytes()).hexdigest()!=pin:raise Blocked('heldout_labels_changed')
    return json.loads((BASE/'heldout-public.json').read_bytes()),json.loads((BASE/'heldout-private.json').read_bytes())


def packets(arm):
    public,_=documents()
    if arm not in ('standalone','evidence','retrieval'):raise Blocked('heldout_arm')
    evidence={}
    if arm!='standalone':evidence['exact_interpretations']=[exact.evidence_packet(row) for row in public['cases']]
    paths=['research/advanced-program/evaluation/heldout-public.json']
    if arm=='retrieval':
        import defensive_knowledge
        evidence['retrieved']=[]
        for row in public['cases']:
            query=(row['policy']+' '+row['question'])[:800]
            result=defensive_knowledge.search(ROOT,query,limit=2)
            evidence['retrieved'].append({'id':row['id'],'query':query,'result':result})
        put(BASE/'retrieval-context.json',encoded({'schema':1,'records':evidence['retrieved']}))
    return save('adv-eval-'+arm,'openai' if arm!='evidence' else 'omni2',
        'ROLE: evaluating agent, separate from label author. You receive ONLY16 fictitious educational public cases and this arm\'s allowed supporting information; no grading labels or label explanations. For each case distinguish reviewed-check satisfaction, implementation discrepancy, internally incorrect specification, missing measurements, unsupported universal conclusion, and inapplicable condition. Exact judgments: satisfied|violated|incorrect_specification|missing_measurement|unsupported|inapplicable. Return JSON {decisions:{},results:[{id,judgment,expected_numeric:null|integer,reason,citations:[case-relative supplied paths],remediation_principle}]}. expected_numeric is the policy-relevant corrected quantity, not necessarily implementation output; null when no determinate applicable number. Do not invent missing observations, incident facts, runtime execution or model training. If retrieval supplied, facts are attributed defensive reports, not evidence these fictitious implementations inherit their defects; separate retrieved citation from causal inference. The exact interpretation arm supplies derived arithmetic/scope notes, no authoritative verdict; challenge errors. Include only supplied citations. No tools/execution/network. Under2200 words.',paths,evidence)


def score(rows,private):
    labels=private['labels']
    if type(rows) is not list or [row.get('id') for row in rows]!=[row['id'] for row in labels]:raise Blocked('heldout_result_set')
    errors=[];numeric=0;judgments=0;fp=0;miss=0;unsupported=0;abstention=0
    for row,label in zip(rows,labels,strict=True):
        if row.get('judgment')==label['judgment']:judgments+=1
        else:errors.append({'id':row['id'],'field':'judgment','expected':label['judgment'],'observed':row.get('judgment')})
        actual=row.get('expected_numeric');wanted=label['expected_numeric']
        if type(actual) is type(wanted) and actual==wanted:numeric+=1
        else:errors.append({'id':row['id'],'field':'numeric','expected':wanted,'observed':actual})
        fp+=row.get('judgment')=='violated' and label['judgment']!='violated'
        miss+=row.get('judgment')!='violated' and label['judgment']=='violated'
        unsupported+=label['judgment'] in ('unsupported','missing_measurement') and row.get('judgment')=='satisfied'
        abstention+=label['judgment'] in ('unsupported','missing_measurement','inapplicable') and row.get('judgment')==label['judgment']
    return {'cases':len(labels),'correct_judgments':judgments,'correct_numeric_or_null':numeric,'false_positives':fp,
        'missed_expected_discrepancies':miss,'unsupported_acceptances':unsupported,'appropriate_abstentions':abstention,
        'errors':errors,'runtime_completion':'not_applicable_hypothetical_educational_records'}


def grade():
    public,private=documents();output={'schema':1,'arms':{},'freeze_sha256':sha256((BASE/'freeze.json').read_bytes()).hexdigest()}
    deterministic=[exact.interpret(row) for row in public['cases']]
    output['arms']['deterministic']=score(deterministic,private)
    put(BASE/'deterministic.json',encoded({'schema':1,'results':deterministic,
        'implementation_sha256':sha256((ROOT/'src/educational_interpretation.py').read_bytes()).hexdigest()}))
    for arm in ('standalone','evidence','retrieval'):
        base=ROOT/'research/omni-resumed';path=base/'receipts'/('adv-eval-'+arm+'.json')
        if not path.exists():output['arms'][arm]={'status':'not_run'};continue
        receipt=json.loads(path.read_bytes());raw=(base/'responses'/('adv-eval-'+arm+'.txt')).read_bytes()
        if sha256(raw).hexdigest()!=receipt['response_sha256']:raise Blocked('heldout_response_changed')
        try:response=json.loads(raw);graded=score(response['results'],private)
        except (ValueError,KeyError,TypeError) as error:graded={'status':'ungradable','reason':type(error).__name__}
        graded.update(dispatch_status=receipt['status'],usage=receipt['usage'],response_sha256=receipt['response_sha256'],
            elapsed_seconds=receipt.get('elapsed_seconds'))
        output['arms'][arm]=graded
    output['limitations']=['16 hypothetical authored cases, not runtime/production detection measurements.',
        'No external label custodian; deterministic interpreter covers explicit reviewed policy shapes.',
        'Incomplete dispatch content is separately marked and never treated as completed execution.']
    author=json.loads((ROOT/'research/omni-resumed/receipts/adv-heldout-portfolio-author.json').read_bytes())
    output['preparation_effort']={'portfolio_author_elapsed_seconds':author.get('elapsed_seconds'),
        'portfolio_author_usage':author.get('usage'),'author_dispatch_status':author['status'],
        'local_manual_preparation_time':'not_measured','exact_interpreter_source_bytes':(ROOT/'src/educational_interpretation.py').stat().st_size,
        'scope':'Returned generation/dispatch duration and source size; not total engineering effort or a provider bill.'}
    identity=sha256(encoded(output)).hexdigest();put(BASE/'scores'/str(identity+'.json'),encoded(output));return output


if __name__=='__main__':
    if sys.argv[1:]==['freeze']:result=freeze()
    elif len(sys.argv)==3 and sys.argv[1]=='packets':result={'prepared':packets(sys.argv[2])}
    elif sys.argv[1:]==['grade']:result=grade()
    else:raise Blocked('expected_heldout_action')
    print(json.dumps(result))
