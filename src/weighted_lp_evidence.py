"""Revalidate the independently reviewed finite weighted LP closure and original opposed controls."""
from hashlib import sha256
import json

from foundation import Blocked, bounded_read, local_path
import package_evidence
import reviewed_candidates
import verification
import workflow_plan
import weighted_transition_evidence
from package_gate import unique_fields

REQUIREMENT='lp-entry-exit-fee-ledger'
INDEX='research/milestone-weighted/acceptance.json'
INDEX_PIN='723bbf367deb36358750ffa74e112db4fdb95af42b8e6289fb7153a742c78661'
RUNS=('clean','history','gross','entry','reverse','rollback','beneficiary')


def scoped_review(root,binding,decision_keys):
    """Preserve an earlier whole-gate veto while checking its narrower accepted decision."""
    packet_raw=reviewed_candidates.pinned(root,binding['packet'])
    receipt=json.loads(reviewed_candidates.pinned(root,binding['receipt']),object_pairs_hook=unique_fields)
    response_raw=reviewed_candidates.pinned(root,binding['response'])
    response=json.loads(response_raw,object_pairs_hook=unique_fields)
    if (receipt['status']!='completed' or receipt['model']!='gpt-6.1-sol'
            or receipt['provider'] not in ('openai','omni2')
            or receipt['packet_sha256']!=sha256(packet_raw).hexdigest()
            or receipt['response_sha256']!=sha256(response_raw).hexdigest()):
        raise Blocked('weighted_scoped_review_receipt_invalid')
    decision=response
    for key in decision_keys:decision=decision[key]
    if decision!='accept_bounded':raise Blocked('weighted_scoped_review_veto')
    packet=json.loads(packet_raw,object_pairs_hook=unique_fields)
    for path,row in packet['files'].items():
        reviewed_candidates.pinned(root,{'path':path,'sha256':row['sha256']})
    return {'id':binding['id'],'decision_path':list(decision_keys),'acceptance':decision,
        'whole_review_acceptance':response.get('acceptance',response.get('decisions',{}).get('acceptance')),
        'authority':'advisory_review_adjudicated_by_local_lead'}


def required_runs(bindings):
    if (type(bindings) is not list or tuple(row['name'] for row in bindings)!=RUNS
            or len({row['job'] for row in bindings})!=len(RUNS)
            or len({row['workflow']['path'] for row in bindings})!=len(RUNS)):
        raise Blocked('weighted_required_source_controls_incomplete')
    for row in bindings:
        clean=row['name']=='clean'
        counts=row['counts']
        if (row['transitions']!=('verified' if clean else 'mismatch')
                or any(type(value) is not int or value<0 for value in counts.values())
                or (counts!={'satisfied':64} if clean else
                    set(counts)!={'satisfied','violated'} or counts['violated']<1 or sum(counts.values())!=64)):
            raise Blocked('weighted_required_source_control_verdict_invalid')


def frozen_reference(root,index):
    reference_raw=reviewed_candidates.pinned(root,index['reference'],32768)
    frozen=json.loads(reviewed_candidates.pinned(root,index['frozen_reference'],32768),object_pairs_hook=unique_fields)
    expected=weighted_transition_evidence.reference(root).build_reference()['expected_measurements']
    if (sha256(reference_raw).hexdigest()!=frozen['reference_sha256'] or frozen['expected']!=expected):
        raise Blocked('weighted_frozen_reference_disagrees')
    return expected


def runtime(root,binding,read_job):
    workflow=workflow_plan.read(root,binding['workflow']['path'],binding['workflow']['sha256'])
    assertions=workflow['assertions']
    if (set(assertions['packages'])!={'pool'} or len(assertions['checks'])!=64
            or any(row['requirement']!=REQUIREMENT or row['purpose']!='assessment' for row in assertions['checks'])):
        raise Blocked('weighted_assertion_scope_changed')
    pack=assertions['packages']['pool']
    source=workflow['packages']['pool']['scope']['source']
    job=read_job(binding['job'])
    if job['id']!=binding['job']:raise Blocked('weighted_runtime_job_substitution')
    trace=package_evidence.trace(root,job,pack['project'],source,pack['manifest_sha256'],binding['evidence_sha256'])
    result=verification.evaluate(assertions,{'pool':job['id']},lambda _:job)
    if result['status_counts']!=binding['counts']:
        raise Blocked('weighted_expected_source_controls_changed')
    forge=next(row for row in trace['tools'] if row['tool']=='forge-package')
    transitions=weighted_transition_evidence.inspect(root,forge)
    if transitions['status']!=binding['transitions']:
        raise Blocked('weighted_raw_transition_verdict_changed')
    return {'name':binding['name'],'job':job['id'],'sha256':binding['evidence_sha256'],'counts':result['status_counts'],
        'transitions':transitions,'checks':[row['id'] for row in result['checks'] if row['status']=='satisfied'],
        'recorder_sha256':sha256(bounded_read(local_path(root,source+'/contracts/Recorder.sol'),65536)).hexdigest(),
        'asset_sha256':sha256(bounded_read(local_path(root,source+'/contracts/Asset.sol'),32768)).hexdigest(),
        'source_sha256':sha256(bounded_read(local_path(root,source+'/contracts/Pool.sol'),32768)).hexdigest(),
        'samples':trace['samples']}


def published(root,read_job):
    raw=bounded_read(local_path(root,INDEX),16384)
    if sha256(raw).hexdigest()!=INDEX_PIN:
        raise Blocked('weighted_acceptance_index_changed')
    index=json.loads(raw,object_pairs_hook=unique_fields)
    if type(index['schema']) is not int or index['schema']!=1 or index['requirement']!=REQUIREMENT or index['decision']!='accept_bounded':
        raise Blocked('weighted_acceptance_not_accepted')
    required_runs(index['runtime'])
    review=reviewed_candidates.reviewed(root,index['review'],REQUIREMENT)
    reference_review=scoped_review(root,index['reference_review'],('decisions','specification_and_reference'))
    clean_review=scoped_review(root,index['clean_trace_review'],('decisions',REQUIREMENT,'clean_trace'))
    expected=frozen_reference(root,index)
    runs=[runtime(root,binding,read_job) for binding in index['runtime']]
    if (len({row['recorder_sha256'] for row in runs})!=1 or len({row['asset_sha256'] for row in runs})!=1
            or len({row['source_sha256'] for row in runs})!=len(RUNS)):
        raise Blocked('weighted_source_control_isolation_changed')
    clean=runs[0]
    if clean['counts']!={'satisfied':64} or clean['transitions']['status']!='verified':
        raise Blocked('weighted_clean_not_verified')
    if [row[1] for row in clean['samples']]!=[row['expected'] for row in expected]:
        raise Blocked('weighted_scalar_reference_disagrees')
    for row in runs:row.pop('samples')
    return {'status':'verified','job':clean['job'],'sha256':clean['sha256'],'requirement':REQUIREMENT,
        'evidence_kind':'implementation','counts':clean['counts'],'checks':clean['checks'],'runs':runs,'review':review,
        'scoped_reviews':{'reference':reference_review,'clean_trace':clean_review},
        'mathematical_reference':'independently authored Fraction reference reexecuted against all transition states',
        'formal_or_source_equivalence':'not_established','limitations':index['limitations'],'index_sha256':INDEX_PIN}
