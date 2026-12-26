"""Independent activation gate for optional historical supplements; original retrieval is preserved."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from advanced_acceptances import binding,reviewed
import curated_history
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put


def prepare():
    payload={'schema':1,'supplements':[
        {'format':'early','publication':binding('research/advanced-program/history/early-sources/accepted-corrected-supplement.json'),
         'source_ledger':binding('research/advanced-program/history/early-sources/source-ledger.json'),'review_decision':'source_supplement'},
        {'format':'typed','publication':binding('research/advanced-program/history/bulk/accepted-supplement.json'),'review_decision':'bulk_supplements'}],
        'original_bindings':{p:binding(p) for p in ('knowledge/defensive/index.json','knowledge/defensive/incidents-adjudicated.json',
                                                  'knowledge/defensive/sources.json','src/defensive_knowledge.py')},
        'scope':'Optional source-attributed supplements, independently accepted separately from unchanged active base retrieval.'}
    put(ROOT/curated_history.PAYLOAD,encoded(payload))
    paths=[curated_history.PAYLOAD,'src/curated_history.py','src/history_curation.py','src/defensive_knowledge.py']
    for row in payload['supplements']:
        paths.append(row['publication']['path'])
        if row.get('source_ledger'):paths.append(row['source_ledger']['path'])
    return save('adv-history-supplement-retrieval-integration','openai',
        'ROLE: independent source/retrieval trust-boundary integrator, not record authors or loader author.\n'
        'SCOPE: optional supplemental retrieval,32 source records (9 early for8 incidents plus23 typed records), '
        'separate from original42-record trusted index and loader. Both supplements now have completed explicit '
        'independent source acceptance. No historical original receipt reclassified.\n'
        'SOURCES: exact payload/loader/dependency and accepted publications/early ledger.\n'
        'OUTPUT: JSON {decisions:{acceptance:accept_bounded|reject|incomplete,supplemental_retrieval:same},'
        'blockers:[],findings:[],limits:[]}. Check exact source/proposal/record sets, completed authorized review '
        'bindings, dependency pinning, field epistemic labels, citation verification, unresolved/secondary exclusion '
        'and explicit exact environment filters. No text executes. Review gating must reject changed records, '
        'incomplete/vetoed receipts or unreviewed implementation/dependency. '
        'Index will bind this completed review, exact payload and loader dependencies only after acceptance. '
        'BM25 lexical similarity is not causal applicability. Explicit same incident_key collapses duplicate '
        'context; cross-batch identities remain unresolved absent explicit mapping. '
        'Early supplement publication retrieval_activation_authorized:false records its earlier source-only '
        'scope; THIS separate integration is the only proposed activation decision. '
        'Source-attributed recommendations do not establish implementation truth, effective remediation or '
        'detection improvements. Source manifests and original42 active retrieval stay unchanged.\n'
        'RULES: Do not guess. Cite source lines for concrete trust defects or unsupported promotions.\n'
        'BLOCKED: return exact remaining gate, no inferred acceptance.\nBUDGET:<=1000 words.',paths)


def activate():
    name='adv-history-supplement-pinned-integration-v2'
    packet,response,review=reviewed(name)
    if response['decisions'].get('supplemental_retrieval')!='accept_bounded' or response['blockers']:
        raise Blocked('supplemental_retrieval_veto')
    payload=json.loads((ROOT/curated_history.PAYLOAD).read_bytes())
    for path,pin in payload['original_bindings'].items():
        if binding(path)!=pin:raise Blocked('original_retrieval_changed')
    index={'schema':1,'decision':'accept_bounded','review':{'id':name,**review},
        'payload':binding(curated_history.PAYLOAD),'implementation':binding(curated_history.IMPLEMENTATION),
        'dependencies':[binding(path) for path in sorted(curated_history.DEPENDENCIES)]}
    put(ROOT/curated_history.INDEX,encoded(index))
    _,rows=curated_history.load(ROOT)
    sample=curated_history.search(ROOT,'liquidity accounting rounding reserve',limit=3)
    result={'schema':1,'status':'accepted_optional_retrieval','source_records':len(rows),
        'index':binding(curated_history.INDEX),'original_base_records':42,'combined_source_records':sample['record_count'],
        'default_eligible':sample['eligible_count'],'review':{'id':name,**review},'limits':response['limits']}
    put(ROOT/'research/advanced-program/history/bulk/retrieval-acceptance.json',encoded(result))
    return result


if __name__=='__main__':
    print(json.dumps({'prepare':prepare,'activate':activate}[sys.argv[1]]()))
