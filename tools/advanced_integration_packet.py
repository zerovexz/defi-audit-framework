"""Final evidence-integration review of implemented and executed advanced program work."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put


def prepare():
    base=ROOT/'research/advanced-program';evidence={}
    for key,path in [('financial','financial/runtime-summary.json'),('remediation','remediation/result.json'),
        ('engine_contribution','engines/contribution.json'),('history_disposition','history/disposition-summary-v2.json')]:
        evidence[key]=json.loads((base/path).read_bytes())
    evidence['native']={language:json.loads((ROOT/f'runs/advanced-native/{ident}/grade.json').read_bytes())
        for language,ident in [('rust','ade4ffa0950c4d878f704b946b3684ab'),('go','f8cff01b13a74b5aa890503f3577d501')]}
    evidence['sbf']=json.loads((ROOT/'runs/advanced-sbf/9648094784a44ba2aaee9085582cab41/grade.json').read_bytes())
    evidence['validation']={'host':{'run':396,'passed':391,'default_skips':5},'explicit_wsl':{'passed':5,'run':5},
        'additional_retrieval_boundary':{'passed':6,'run':6},'meaning':'Observed local command results; final full suite may include later added modules.'}
    paths=['src/defensive_knowledge.py','knowledge/defensive/incidents-adjudicated.json','knowledge/defensive/sources.json',
        'research/omni-resumed/responses/adv-history-records-review.txt',
        'research/omni-resumed/responses/adv-knowledge-adjudication-review.txt',
        'research/omni-resumed/responses/adv-retrieval-activation-review.txt',
        'tests/test_defensive_knowledge.py','tools/native_package_entry.py','tools/advanced_native_assurance.py',
        'src/sequence_properties.py','src/advanced_financial_evidence.py','tools/advanced_engine_assurance.py',
        'tests/test_advanced_financial_evidence.py','tests/test_sbf_evidence.py']
    return save('adv-final-evidence-integration','omni2',
        'ROLE: independent FINAL integration evidence reviewer. This is a new review of executed remediation, strengthened native provenance/case privacy, tested retrieval trust boundary and original runtime comparison, not a retry/reclassification of earlier interrupted dispatches. Earlier history authors and semantic reviewers supplied complete advisory content; their incomplete receipts stay incomplete and cannot activate retrieval. Three prior semantic reviews explicitly accepted the exact42-record source-attributed subset after corrections. Read supplied final records and those findings; final independent acceptance may approve only this precise subset and current code after actual gate tests, not incident truth or comprehensive history. This completed final receipt would be required by local index activation. Current loader binds exact record/source-registry/implementation hashes, provider/model/authorization, id, reviewed packet and response, rejects incomplete receipts, excludes5 unresolved+5 secondary records by default, and returns cited defensive records without archive bodies. Native recorded cleanup claim is corrected to attempted sweep, fresh case cwd and all header/helper inputs now bound; broad per-case adversarial isolation remains unestablished. Financial scope:18 range actions/37 snapshots and25 cohort actions/50 snapshots; all required controls observed; generic conservation differs from semantic reference equality. Three known defects repaired independently, then executed successfully with unchanged references and recorder; do not infer production effectiveness.13 adapter contract controls prevent incorrect completion; separate real layout/CurveSim clean execution exists. Decide compact JSON decisions.acceptance accept_bounded/reject/incomplete, decisions.knowledge_retrieval accept_bounded/reject/incomplete, plus blockers[] and limitations[]. Maximum900 words. Preserve original89/97 and no comprehensive detection claim. Reviewer does not execute. Gate acceptance here concerns the exact bounded local evidence-integration scope, not any still-undispatched Quint/crypto/register work.',
        paths,evidence)


if __name__=='__main__':print(json.dumps({'prepared':prepare()}))
