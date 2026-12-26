"""Revalidate and publish this milestone separately from the immutable 27-assignment baseline."""
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
import assessment
import assessment_workflow
import defensive_coverage
from foundation import Blocked
import milestone_acceptance
import milestone_evaluation
import milestone_taxonomy
import milestone_validation
from package_preparation import encoded
from phase2 import Queue
from product_acceptance import put
import weighted_lp_evidence

BASE=ROOT/'research/milestone-results'
OMNI=ROOT/'research/omni-resumed'


def pin(path):return {'path':path,'sha256':sha256((ROOT/path).read_bytes()).hexdigest()}


def tokens_empty():return dict(input=0,output=0,reasoning=0,cache_read=0,cache_write=0)


def providers():
    baseline=json.loads((OMNI/'results.json').read_bytes())['provider']
    rows=[]
    totals={status:tokens_empty() for status in ('completed','incomplete')}
    missing={status:0 for status in totals}
    for path in sorted((OMNI/'receipts').glob('ms-*.json')):
        receipt=json.loads(path.read_bytes());name=receipt['id'];status=receipt['status']
        if status not in totals:raise Blocked('unexpected_milestone_dispatch_status')
        packet=OMNI/'packets'/path.name
        if sha256(packet.read_bytes()).hexdigest()!=receipt['packet_sha256']:raise Blocked('milestone_packet_changed')
        if (receipt['provider'] not in ('openai','omni2') or receipt['model']!='gpt-6.1-sol'
                or receipt['endpoint']!='https://sub.omniai.cc/v1' or receipt['native_subscription_used'] is not False
                or receipt['shared_concurrency']!=1 or receipt['tools_available'] or receipt['launcher_automatic_retries']!=0):
            raise Blocked('milestone_provider_route_changed')
        response=OMNI/'responses'/(name+'.txt')
        if receipt.get('response_sha256') and (not response.is_file() or sha256(response.read_bytes()).hexdigest()!=receipt['response_sha256']):
            raise Blocked('milestone_response_changed')
        telemetry=receipt['session_telemetry']
        if (not telemetry['available'] or telemetry['saved_accounts'] or telemetry['saved_credentials'] or telemetry['tool_content_parts']):
            raise Blocked('milestone_isolation_record_disagrees')
        for message in telemetry['messages']:
            if message['model']['providerID']!=receipt['provider'] or message['model']['id']!=receipt['model']:
                raise Blocked('milestone_recorded_model_changed')
            if status=='completed' and message['finish']!='stop':raise Blocked('completed_dispatch_has_nonterminal_message')
            value=message['tokens']
            if value is None:missing[status]+=1;continue
            for category in ('input','output','reasoning'):totals[status][category]+=value.get(category,0)
            for category in ('read','write'):totals[status]['cache_'+category]+=value.get('cache',{}).get(category,0)
        rows.append({'id':name,'provider':receipt['provider'],'status':status,
            'receipt':pin(path.relative_to(ROOT).as_posix()),'packet_sha256':receipt['packet_sha256'],
            'response_sha256':receipt.get('response_sha256'),'started_utc':receipt['started_utc'],
            'finished_utc':receipt['finished_utc'],'elapsed_seconds':receipt.get('elapsed_seconds'),
            'code':receipt.get('code'),'session_token_records':receipt.get('usage'),
            'session_retry_parts':telemetry['retry_content_parts'],
            'recorded_error_events':len(receipt.get('errors',[]))})
    if {path.stem for path in (OMNI/'dispatches').glob('ms-*.json')}!={row['id'] for row in rows}:
        raise Blocked('milestone_dispatch_missing_receipt')
    intervals=sorted(baseline['rows']+rows,key=lambda row:datetime.fromisoformat(row['started_utc']))
    if any(datetime.fromisoformat(left['finished_utc'])>datetime.fromisoformat(right['started_utc']) for left,right in zip(intervals,intervals[1:])):
        raise Blocked('recorded_generation_intervals_overlap')
    completed=sum(row['status']=='completed' for row in rows)
    return {'schema':1,'milestone_dispatches':len(rows),'milestone_completed':completed,
        'milestone_incomplete':len(rows)-completed,'baseline_completed':baseline['completed'],
        'cumulative_completed':baseline['completed']+completed,'cumulative_dispatches':baseline['assignments']+len(rows),
        'by_provider':{provider:{status:sum(row['provider']==provider and row['status']==status for row in rows) for status in totals}
            for provider in ('openai','omni2')},
        'session_tokens_by_dispatch_status':totals,'missing_message_token_records':missing,
        'cumulative_completed_session_tokens':{key:baseline['session_tokens'][key]+totals['completed'][key] for key in tokens_empty()},
        'provider_charge':None,'actual_http_attempt_count':None,'launcher_retries':0,'key_fallbacks':0,
        'recorded_dispatch_intervals_nonoverlapping':True,
        'observed_session_retry_parts':sum(row['session_retry_parts'] for row in rows),
        'limits':'Known raw OpenCode token categories only; null token records remain unknown. Catalog estimates are not provider charges. Error events and zero session retry parts do not establish underlying HTTP attempt counts.',
        'rows':rows}


def frozen_inputs():
    rows={}
    for cycle,key in ((1,'tests/labels/product-workflow-evaluation.json'),(3,'tests/labels/product-cycle3-evaluation.json')):
        base=ROOT/f'research/product-cycle{cycle}/evaluation'
        commitment=json.loads((base/'commitment.json').read_bytes())
        cases=base/'cases.json'
        if sha256(cases.read_bytes()).hexdigest()!=commitment['cases_sha256'] or pin(key)['sha256']!=commitment['labels_sha256']:
            raise Blocked('original_frozen_inputs_changed')
        rows[str(cycle)]={'labels':pin(key),'cases':pin(cases.relative_to(ROOT).as_posix())}
    return rows


def resume_weighted(queue):
    index=json.loads((ROOT/weighted_lp_evidence.INDEX).read_bytes())
    before=queue.db.execute('select count(*) from task').fetchone()[0]
    rows=[]
    for binding in index['runtime']:
        name='milestone-weighted-trace'+('' if binding['name']=='clean' else '-'+binding['name'])
        base=ROOT/'research/milestone-weighted'/name
        identity=json.loads((base/'identity.json').read_bytes())['id']
        assessment_workflow.execute(ROOT,queue,identity,assessment.execute,assessment.attach_scope)
        result=assessment_workflow.report(ROOT,queue,identity,lambda job:assessment.report(queue,job))
        if result!=json.loads((base/'result.json').read_bytes()):raise Blocked('weighted_terminal_resume_changed')
        rows.append({'name':binding['name'],'workflow':identity,'job':binding['job'],'result_unchanged':True})
    after=queue.db.execute('select count(*) from task').fetchone()[0]
    if before!=after:raise Blocked('weighted_resume_created_new_job')
    return {'runs':rows,'new_jobs':after-before}


def publish(label):
    validation=milestone_validation.host(label)
    if validation['status']!='passed':raise Blocked('passing_host_validation_required')
    prior=json.loads((ROOT/'research/milestone-validation/prior.json').read_bytes())
    for value in prior.values():
        if pin(value['log']['path'])!=value['log']:raise Blocked('prior_validation_log_changed')
    baseline_paths=('research/omni-resumed/results.json','research/omni-resumed/coverage.json','research/milestone-coverage/matrix.json')
    baseline_pins=[pin(path) for path in baseline_paths]
    milestone_acceptance.native();milestone_acceptance.planning()
    consumer_review=milestone_acceptance.review('ms-weighted-consumer-review')
    queue=Queue(ROOT/'runs/queue.sqlite3')
    with closing(queue.db):
        coverage=defensive_coverage.coverage(ROOT,lambda job:assessment.report(queue,job))
        terminal=resume_weighted(queue)
    remaining=[row['id'] for row in coverage['requirements'] if row['operational_evidence']=='unsupported']
    if (coverage['total'],coverage['bounded_anchors'],coverage['partial'],len(remaining))!=(97,89,0,8):
        raise Blocked('milestone_coverage_disagrees')
    put(ROOT/'research/milestone-coverage/consumer-acceptance.json',encoded({'schema':1,'decision':'accept_bounded',
        'adjudicator':'local_lead','review':consumer_review,'verified_runtime_jobs':7,
        'boundary':'Reviewed local publication, exact original sources and frozen evidence; no adversarial execution attestation.'}))
    put(ROOT/'research/milestone-coverage/current-coverage.json',encoded(coverage))
    (ROOT/'docs/DEFENSIVE_COVERAGE.md').write_bytes(defensive_coverage.render(coverage).encode())
    matrix=milestone_taxonomy.build()
    evaluation=milestone_evaluation.run()
    if evaluation['matched']!=evaluation['cases']:raise Blocked('supplemental_evaluation_changed')
    standard_index=json.loads((ROOT/'research/milestone-standards/sources.json').read_bytes())
    for row in standard_index['records']:
        if pin('research/milestone-standards/'+row['id']+'.md')['sha256']!=row['sha256']:raise Blocked('retained_primary_text_changed')
    usage=providers();put(BASE/'provider-usage.json',encoded(usage))
    result={'schema':1,'decision':'milestone_complete_with_bounded_acceptance',
        'coverage':{'total':97,'bounded':89,'prior_bounded':88,'unsupported':remaining,'partial':0},
        'native_acceptance':pin('research/milestone-solana/acceptance.json'),
        'planning_acceptance':pin('research/milestone-coverage/planning-acceptance.json'),
        'weighted_acceptance':pin(weighted_lp_evidence.INDEX),'weighted_consumer_acceptance':pin('research/milestone-coverage/consumer-acceptance.json'),
        'current_coverage':pin('research/milestone-coverage/current-coverage.json'),
        'current_matrix':pin(matrix['source']),'preserved_baselines':baseline_pins,
        'weighted_terminal_resume':terminal,'supplemental_evaluation':pin('research/milestone-evaluation/results.json'),
        'original_frozen_inputs':frozen_inputs(),'provider_usage':pin('research/milestone-results/provider-usage.json'),
        'validation':pin('research/milestone-validation/'+label+'/result.json'),
        'prior_validation':pin('research/milestone-validation/prior.json'),
        'retained_standards':pin('research/milestone-standards/sources.json'),
        'inventory_change':{'adapters':0,'methods':0,'combinations':0},
        'limitations':['Local obligation denominator is not taxonomy-wide or production security coverage.',
            'Native host Rust builtin uses reviewed trusted processors and a trusted observer; no SBF/CPI/Anchor/SPL/Token-2022 or cluster equivalence.',
            'Weighted acceptance is the finite 2:1, two-LP, scale-600 history with ordinary assets; no arbitrary rational denominators, final closure or deployed assurance.',
            'Supplemental evaluation is development-authored and not blinded; no new AI comparison or generalization claim.',
            'Five Rust notice texts and redistribution qualification remain unresolved; source formal equivalence and production proof setup trust remain unestablished.',
            'Provider charges, missing token records and underlying HTTP attempt counts remain unknown; three incomplete dispatches retain their original status.'],
        'workspace':'Local files only; this workspace is not a Git repository, and no commit, push or deployment was performed.'}
    if [pin(path) for path in baseline_paths]!=baseline_pins:raise Blocked('original_baseline_changed_during_publication')
    put(BASE/'results.json',encoded(result))
    return {'coverage':result['coverage'],'host_tests':validation['tests'],'host_default_skips':validation['default_skips'],
        'separate_wsl_passes':5,'evaluation':{'cases':evaluation['cases'],'matched':evaluation['matched']},
        'milestone_completed_assignments':usage['milestone_completed'],'incomplete_assignments':usage['milestone_incomplete'],
        'cumulative_completed_assignments':usage['cumulative_completed'],'provider_session_tokens':usage['session_tokens_by_dispatch_status'],
        'weighted_new_jobs_on_resume':terminal['new_jobs']}


if __name__=='__main__':
    if len(sys.argv)!=2:raise Blocked('expected_existing_or_new_host_validation_label')
    print(json.dumps(publish(sys.argv[1])))
