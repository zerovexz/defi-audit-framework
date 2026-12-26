"""Criterion-level review of original open obligations; preserve the historical milestone."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from advanced_acceptances import binding,reviewed
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put

BASE=ROOT/'research/advanced-program/gate-adjudication'


def prepare():
    coverage=json.loads((ROOT/'research/advanced-program/current-coverage.json').read_bytes())
    open_rows=[{key:row[key] for key in ('id','requirement','acceptance','assumptions','limitations')}
               for row in coverage['requirements'] if row['operational_evidence']!='verified']
    evidence={
        'concentrated-position-crossing':[
            'specifications/financial/advanced-concentrated.md',
        ],
        'stableswap-liquidity-shock':['specifications/financial/advanced-stableswap-shocks.md',
            'specifications/financial/advanced-stableswap-review.md','references/advanced_stableswap.py',
            'assessments/advanced-stableswap/contracts/StablePool.sol','research/advanced-program/stableswap/freeze.json',
            'research/advanced-program/stableswap/acceptance.json'],
        'bridge-finality-rollback':['specifications/financial/advanced-bridge-recovery.md',
            'specifications/financial/advanced-bridge-review.md','assessments/advanced-bridge/contracts/Bridge.sol',
            'research/advanced-program/bridge/freeze.json','research/advanced-program/bridge/acceptance.json',
            'research/advanced-program/bridge/direct-books/acceptance.json'],
        'native-implementation-admission':['src/native_package.py','tools/native_package_entry.py',
            'tools/native_package_runner.sh','tools/advanced_native_assurance.py',
            'research/advanced-program/native/approved.json',
            'assessments/advanced-native-rust/native-package.json','assessments/advanced-native-rust/src/main.rs',
            'assessments/advanced-native-rust/src/ledger.rs','assessments/advanced-native-go/native-package.json',
            'assessments/advanced-native-go/main.go','assessments/advanced-native-go/ledger/ledger.go',
            'runs/advanced-native/ade4ffa0950c4d878f704b946b3684ab/grade.json',
            'runs/advanced-native/ade4ffa0950c4d878f704b946b3684ab/stdout.json',
            'runs/advanced-native/f8cff01b13a74b5aa890503f3577d501/grade.json',
            'runs/advanced-native/f8cff01b13a74b5aa890503f3577d501/stdout.json'],
    }
    # Do not dispatch missing-source guesses; each criterion gets an independently reviewable packet.
    evidence.pop('concentrated-position-crossing')
    put(BASE/'original-open-criteria.json',encoded({'schema':1,'criteria':open_rows,
        'source':binding('research/advanced-program/current-coverage.json'),'historical_milestone':'89/97 immutable'}))
    names=[]
    for i,(ident,paths) in enumerate(evidence.items()):
        criterion=next(r for r in open_rows if r['id']==ident)
        name='adv-original-gate-'+ident
        names.append(save(name,'openai' if i%2==0 else 'omni2',
            'ROLE: independent original-obligation criterion adjudicator.\n'
            'SCOPE: exact unchanged acceptance criterion in evidence.criterion, supplied finite implementations '
            'and separately accepted runtime records. This is a NEW criterion-level decision; earlier reviews '
            'explicitly deferred original gates. Preserve original89/97 publication and all earlier receipts.\n'
            'SOURCES: exact policy/source/reference and accepted evidence. Historical statements that a gate stays '
            'open are prior scope decisions, not substitutes for checking the criterion now.\n'
            'OUTPUT: JSON {decisions:{acceptance:accept_bounded|reject|incomplete,original_gate:accept_bounded|open},'
            'criterion_id:string,criterion_checks:[{clause,status:satisfied|missing,source:string}],blockers:[],limits:[]}. '
            'Assess every clause of the unchanged acceptance and assumptions. No automatic promotion for compile '
            'success or unrelated tests. Bounded native Go+Rust admission is distinct from generic registries; '
            'bridge trusted commitment/local conditional liveness is distinct from real network finality. '
            'If supplied scope satisfies the original finite wording, accept that exact bound; do not silently '
            'expand or weaken criteria. Otherwise keep open and identify the exact missing clause. '
            'This decision will be a separate current adjudication overlay; no rewrite of historical89/97.\n'
            'RULES: Do not guess. Quote supplied source/evidence per clause; no execution claims.\n'
            'BLOCKED: open with exact missing evidence; independent other gates continue.\nBUDGET:<=900 words.',
            paths,{'criterion':criterion,'historical_milestone_preserved':True}))
    return names


def publish():
    criteria=json.loads((BASE/'original-open-criteria.json').read_bytes())
    rows=[]
    for criterion in criteria['criteria']:
        ident=criterion['id'];name='adv-original-gate-'+ident
        receipt=ROOT/'research/omni-resumed/receipts'/(name+'.json')
        row={'criterion':criterion,'historical_status':'open_at_89_of_97','current_decision':'open','missing':[]}
        if receipt.exists():
            packet,response,review=reviewed(name,accepted=False)
            if response.get('criterion_id')!=ident:
                raise Blocked('gate_review_wrong_criterion')
            decision=response['decisions']['original_gate']
            if decision=='accept_bounded':
                if response['decisions']['acceptance']!='accept_bounded' or response['blockers'] or any(r['status']!='satisfied' for r in response['criterion_checks']):
                    raise Blocked('gate_inconsistent_acceptance')
                row['current_decision']='accepted_bounded'
            row.update(review={'id':name,**review},clause_checks=response['criterion_checks'],limits=response['limits'],missing=response['blockers'])
        else:
            row['missing']=[{
                'concentrated-position-crossing':'Current bounded trace exists; dedicated criterion/source-runtime review not complete.',
                'perp-cohort-margin':'Current bounded reference/runtime exists; dedicated criterion/source-runtime review not complete.',
                'production-setup-trust':'No independent approved contribution/ceremony transcript provenance.',
                'move-local-resource-ledger':'No pinned admitted Move VM/runtime implementation evidence.',
                'cairo-local-state-accounting':'No pinned admitted Cairo/Starknet runtime implementation evidence.'}.get(ident,'No completed criterion-level review.')]
        rows.append(row)
    value={'schema':1,'historical_milestone':'89/97 preserved unchanged','original_open_criteria':8,
        'new_bounded_adjudications':sum(r['current_decision']=='accepted_bounded' for r in rows),
        'still_open':sum(r['current_decision']=='open' for r in rows),'records':rows,
        'original_keys_modified':False,'taxonomy_automatic_promotion':False,
        'limits':['Separate current criterion adjudications only; no generic security or detection percentage.',
                  'Source-only/AI review never substitutes for actual observations or independent expected behavior.']}
    put(BASE/'current.json',encoded(value))
    return {k:value[k] for k in ('historical_milestone','new_bounded_adjudications','still_open')}


if __name__=='__main__':
    print(json.dumps({'prepare':prepare,'publish':publish}[sys.argv[1]]()))
