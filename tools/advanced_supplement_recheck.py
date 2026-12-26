"""Recheck full on-disk review/citation chains for the corrected activation scope."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from advanced_acceptances import binding,reviewed
import curated_history
import defensive_knowledge
import history_curation
from advanced_history_supplement import citations
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put


def prepare():
    payload=json.loads((ROOT/curated_history.PAYLOAD).read_bytes())
    checked=[]
    paths=[curated_history.PAYLOAD,'src/curated_history.py','src/history_curation.py',
           'src/foundation.py','src/package_gate.py','tools/advanced_supplement_recheck.py']
    for entry in payload['supplements']:
        publication=json.loads((ROOT/entry['publication']['path']).read_bytes())
        packet,response,review=reviewed(publication['review']['id'])
        proposal=publication['proposal']
        if packet['files'][proposal['path']]['sha256']!=proposal['sha256'] or binding(proposal['path'])!=proposal:
            raise Blocked('supplement_prior_proposal_chain')
        source=json.loads((ROOT/proposal['path']).read_bytes())
        records=source['records'] if entry['format']=='early' else source['document']['records']
        if records!=publication['records'] or response['decisions'][entry['review_decision']]!='accept_bounded':
            raise Blocked('supplement_prior_records_chain')
        if entry['format']=='early':
            ledger=json.loads((ROOT/entry['source_ledger']['path']).read_bytes())
            details={'exact_citations':len(citations(records,ledger))}
        else:
            details=history_curation.validate(ROOT,{'schema':1,'records':records},{r['id']:r for r in publication['sources']})
        checked.append({'publication':entry['publication'],'proposal':proposal,'review':review,
            'prior_decisions':response['decisions'],'source_records':len(records),'local_binding_validation':details})
        paths += [publication['review']['receipt']['path'],publication['review']['response']['path']]
    index,base_rows,_=defensive_knowledge.load(ROOT)
    audit={'schema':1,'status':'local_exact_bindings_and_citations_passed','source_records':sum(r['source_records'] for r in checked),
        'prior_review_chains':checked,'dependencies':[binding(p) for p in sorted(curated_history.DEPENDENCIES)],
        'original_base':{'records':len(base_rows),'index':binding('knowledge/defensive/index.json'),'review':index['review']['id']},
        'original_bindings_unchanged':all(binding(p)==b for p,b in payload['original_bindings'].items()),
        'review_scope':'Local captured verification, not independently authenticated source truth or third-party execution.'}
    path='research/advanced-program/history/bulk/activation-chain-recheck.json'
    put(ROOT/path,encoded(audit));paths.append(path)
    return save('adv-history-supplement-pinned-integration-v2','omni2',
        'ROLE: independent review of corrected supplemental-loader dependency closure and exact-chain verification.\n'
        'SCOPE: materially revised loader after completed reject; preserve original review/42-record index unchanged.\n'
        'SOURCES: complete loader, required local dependency closure, full local chain verifier/receipt, completed '
        'prior source-review receipts and decisions, immutable proposed payload. Earlier source semantic acceptance '
        'is separately completed; do not re-audit every historical article.\n'
        'OUTPUT: JSON {decisions:{acceptance:accept_bounded|reject|incomplete,supplemental_retrieval:same},'
        'blockers:[],findings:[],limits:[]}. Check exact mandatory dependency-set enforcement rejects omissions, '
        'duplicates and unreviewed dependency bytes. The active index will bind exact complete set, loader and '
        'payload to THIS completed review. Evaluate local full-chain verification: authorization/model/ids, '
        'packet/response/source/proposal digests, exact records and citations, all original base bindings. '
        'Accept local captured rechecking with its explicit trust limits; do not claim you recomputed hashes or '
        'saw absent raw bodies. Review is integration of separately accepted source records, not fresh semantic '
        'confirmation of32 incident facts. Reject any implementation path that could activate incomplete/unreviewed '
        'records. Runtime is lexical retrieval only; original42 loader separately gates its own exact bytes. '
        'Explicit same keys collapse context, no cross-batch identity inference. '
        'Earlier source-only activation:false flags are superseded only for optional use through this new '
        'completed integration; no original index overwrite.\n'
        'RULES: Do not guess. Cite supplied exact source for blockers.\n'
        'BLOCKED: exact unresolved integration defect; no broad incident/effectiveness assertions.\nBUDGET:<=850 words.',paths)


if __name__=='__main__':
    print(json.dumps({'prepared':prepare()}))
