"""Publish a provenance-bound advanced-program snapshot without rewriting earlier milestones."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from product_acceptance import put
from package_preparation import encoded
from foundation import Blocked
import defensive_knowledge
import curated_history

BASE=ROOT/'research/advanced-program'


def binding(path):return {'path':path,'sha256':sha256((ROOT/path).read_bytes()).hexdigest()}


def publish():
    result={'schema':1,'authorization':binding('research/advanced-program/authorization.json'),
        'specification':binding('newprmt.txt'),'previous_milestone':'Historical89/97 unchanged; separately reviewed current criterion overlay retained.',
        'native':{},'sbf':{},'financial':{},'knowledge':{},'evaluation':{},'engines':{},'reviews':[],'provider_usage':{},
        'limitations':['No production security percentage, deployed transactions, source equivalence or broad ecosystem qualification.',
            'All runtime execution is approved isolated educational code; source, mathematical expectations, observations and advisory reviews remain distinct.']}
    current_inputs={name:sha256((ROOT/name).read_bytes()).hexdigest() for name in (
        'src/native_package.py','tools/native_package_entry.py','tools/native_package_runner.sh','tools/native_package_stage.py',
        'tools/advanced_go_headers.py','research/advanced-program/native/go-headers.json','tools/locks/litesvm-host.sha256')}
    for language in ('rust','go'):
        rows=[]
        for path in (ROOT/'runs/advanced-native').glob('*/grade.json'):
            row=json.loads(path.read_bytes())
            if row.get('source',{}).get('language')==language and row['status']=='verified':
                rows.append({'grade':binding(path.relative_to(ROOT).as_posix()),'cases':row['cases'],'binary_sha256':row['binary_sha256'],
                    'current_runner':all(row['runner_inputs'].get(name)==pin for name,pin in current_inputs.items())})
        result['native'][language]=rows
    for path in (ROOT/'runs/advanced-sbf').glob('*/grade.json'):
        row=json.loads(path.read_bytes());result['sbf'][path.parent.name]={'grade':binding(path.relative_to(ROOT).as_posix()),
            'status':row['status'],'cases':row.get('cases'),'matched_cases':row.get('matched_cases')}
    path=BASE/'financial/runtime-summary.json'
    if path.exists():result['financial']=json.loads(path.read_bytes())
    for name in ('engines/contribution.json','engines/model-contribution.json','engines/model-acceptance.json',
        'requirement-register.json','requirement-register-v2.json','register-acceptance-v2.json',
        'history/adjudication.json','history/retrieval-acceptance.json','evaluation/freeze.json','evaluation/quality.json',
        'remediation/expectations.json','remediation/result.json','bridge/freeze.json','bridge/control-results.json',
        'bridge/acceptance.json','stableswap/freeze.json','stableswap/control-results.json','stableswap/acceptance.json',
        'bridge/direct-books/freeze.json','bridge/direct-books/recorder-provenance.json',
        'bridge/direct-books/control-results.json','bridge/direct-books/acceptance.json',
        'history/early-sources/source-ledger.json','history/early-sources/recovered-proposal.json',
        'history/early-sources/proposed-supplement.json','history/early-sources/locally-adjudicated-supplement.json',
        'validation/continuation-v2.json','validation/continuation-v3.json','validation/continuation-v4.json',
        'integration-acceptance-v4.json',
        'history/early-sources/accepted-corrected-supplement.json',
        'history/bulk/harvest.json','history/bulk/accepted-supplement.json','history/bulk/retrieval-acceptance.json',
        'bridge/durable/acceptance-batch4.json','bridge/durable/commit-model.json',
        'solana/cpi/acceptance-batch4.json','stableswap/entitlements/acceptance-batch4.json',
        'financial/concentrated-acceptance-v4.json','financial/cohort-acceptance-v4.json',
        'gate-adjudication/current.json','gate-adjudication/current-v4.json',
        'requirement-register-review-v2.json','requirement-register-evidence-v4.json',
        'evaluation/source-batch4/adjudicated-evaluation-v4.json',
        'evaluation/source-batch4/method-contributions.json','evaluation/source-batch4/scores.json',
        'solana/token-candidates/inventory.json','solana/token-base-v4/sources.json',
        'solana/token-base-v4/freeze.json','solana/token-base-v4/latest.json','solana/token-base-v4/candidate-acceptance-v4.json'):
        path=BASE/name
        if path.exists():result.setdefault('artifacts',{})[name]=binding(path.relative_to(ROOT).as_posix())
    knowledge=ROOT/'knowledge/defensive/index.json'
    result['knowledge']={'index_exists':knowledge.exists(),'trusted_index_validated':False,
        'archive_candidates':3486,'complete_source_adjudication':'not_established; all remaining candidates retain unreviewed status'}
    try:
        index,records,_=defensive_knowledge.load(ROOT)
        result['knowledge'].update(trusted_index_validated=True,records=len(records),review=index['review']['id'],
            default_eligible=sum(row['attribution'] not in ('unresolved','secondary_reported') for row in records),
            secondary_opt_in_eligible=sum(row['attribution']!='unresolved' for row in records),
            index=binding('knowledge/defensive/index.json'))
    except (Blocked,OSError,ValueError) as error:result['knowledge']['reason']=str(error)
    supplemental, supplemental_rows = curated_history.load(ROOT)
    combined = curated_history.search(ROOT,'reserve accounting withdrawal')
    result['knowledge']['optional_curated_history']={'source_records':len(supplemental_rows),
        'combined_source_records':combined['record_count'],'default_eligible':combined['eligible_count'],
        'review':supplemental['review']['id'],'index':binding(curated_history.INDEX),
        'limits':combined['limits']}
    supplement=BASE/'history/early-sources/locally-adjudicated-supplement.json'
    if supplement.exists():
        row=json.loads(supplement.read_bytes())
        result['knowledge']['historical_early_source_proposal']={
            key:row[key] for key in ('status','source_records','distinct_reported_incidents',
                'advisory_dispatch_status','independent_acceptance','retrieval_activation_authorized')}
        result['knowledge']['historical_early_source_proposal']['binding']=binding(supplement.relative_to(ROOT).as_posix())
    accepted_supplement=BASE/'history/early-sources/accepted-corrected-supplement.json'
    if accepted_supplement.exists():
        row=json.loads(accepted_supplement.read_bytes())
        result['knowledge']['early_source_supplement']={key:row[key] for key in
            ('status','source_records','distinct_reported_incidents','independent_acceptance','review')}
        result['knowledge']['early_source_supplement']['optional_integration_review']=supplemental['review']['id']
    scores=[]
    for path in (BASE/'evaluation/scores').glob('*.json'):
        value=json.loads(path.read_bytes());scores.append({'binding':binding(path.relative_to(ROOT).as_posix()),'arms':value['arms']})
    result['evaluation']['snapshots']=scores
    audit_path=BASE/'evaluation/source-batch4/adjudicated-evaluation-v4.json'
    if audit_path.exists():
        value=json.loads(audit_path.read_bytes())
        result['evaluation']['source_portfolio']={key:value[key] for key in ('status','label_decisions_checked',
            'arms','executed_repair_successes','retrieval_added_correct','review_added_correct','limits')}
    overlay=json.loads((BASE/'gate-adjudication/current-v4.json').read_bytes())
    result['criterion_adjudications']={key:overlay[key] for key in ('historical_milestone','new_bounded_adjudications','still_open')}
    result['financial']['current_adjudications']=[binding('research/advanced-program/financial/'+name+'-acceptance-v4.json')
        for name in ('concentrated','cohort')]
    from advanced_register_evidence import load as register_evidence
    current_register=register_evidence()
    result['typed_register']={'publication':binding('research/advanced-program/requirement-register-evidence-v4.json'),
        'stage5_local_obligations':sum(row['stage']==5 for row in current_register['records']),
        'wider_taxonomy_promotions':sum(row['kind']=='wider_defensive_requirement' and row['stage']>=3 for row in current_register['records']),
        'stage_counts':current_register['stage_counts']}
    token_marker=BASE/'solana/token-base-v4/latest.json'
    if token_marker.exists():
        marker=json.loads(token_marker.read_bytes())
        token_grade=json.loads((ROOT/marker['grade']['path']).read_bytes())
        result['token_candidate']={'grade':marker['grade'],'status':token_grade['status'],
            'transactions':token_grade.get('transactions'),'token_compatibility_qualified':False,
            'source_build_and_binary_notices':'unresolved','independent_acceptance_present':(BASE/'solana/token-base-v4/candidate-acceptance-v4.json').exists()}
    from advanced_evaluation import grade
    current=grade();score_id=sha256(encoded(current)).hexdigest()
    result['evaluation']['current']={'binding':binding('research/advanced-program/evaluation/scores/'+score_id+'.json'),
        'arms':current['arms'],'retrieval_incremental_accuracy_over_exact_evidence':0,
        'comparison_limit':'Evidence-arm text is gradable but its dispatch remains incomplete; no repeated-trial or production estimate.'}
    for area,path in (('register','register-acceptance-v2.json'),('bridge','bridge/acceptance.json'),
                      ('stableswap','stableswap/acceptance.json'),('bridge_direct_books','bridge/direct-books/acceptance.json')):
        if (BASE/path).exists():result[area]=json.loads((BASE/path).read_bytes())
    receipts=[];totals={provider:Counter() for provider in ('openai','omni2')}
    for path in sorted((ROOT/'research/omni-resumed/receipts').glob('adv-*.json')):
        row=json.loads(path.read_bytes());response=ROOT/'research/omni-resumed/responses'/(row['id']+'.txt')
        receipts.append({'id':row['id'],'provider':row['provider'],'status':row['status'],'code':row.get('code'),
            'receipt':binding(path.relative_to(ROOT).as_posix()),'response':binding(response.relative_to(ROOT).as_posix()) if response.exists() else None,
            'usage':row['usage'],'provider_charge':row['provider_charge']})
        counts=totals[row['provider']];counts['assignments']+=1;counts[row['status']]+=1
        for usage in row.get('usage') or []:
            if usage is None:counts['messages_without_usage']+=1;continue
            for key in ('input','output','reasoning'):counts[key]+=usage.get(key) or 0
            counts['cache_read']+=(usage.get('cache') or {}).get('read') or 0
    result['reviews']=receipts;result['provider_usage']={provider:dict(counts) for provider,counts in totals.items()}
    result['provider_usage_meaning']='Returned token aggregates only; null usage preserved. No verified provider charges or independent quota claim.'
    for path in (ROOT/'runs/advanced-engine').glob('*/grade.json'):
        row=json.loads(path.read_bytes());result['engines'][path.parent.name]={'status':row['status'],'mode':row['mode'],
            'binding':binding(path.relative_to(ROOT).as_posix())}
    identity=sha256(encoded(result)).hexdigest();path=BASE/'reports'/(identity+'.json');put(path,encoded(result))
    return {'report':path.relative_to(ROOT).as_posix(),'sha256':identity,
        'provider_usage':result['provider_usage'],'trusted_retrieval_index':result['knowledge']['trusted_index_validated'],
        'program_completion':'bounded_additions_accepted_remaining_historical_financial_ecosystem_and_trust_scope_open'}


if __name__=='__main__':print(json.dumps(publish()))
