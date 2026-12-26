"""Short focused final integration reviews after source fixes and measured acceptance checks."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from package_preparation import encoded
from product_acceptance import put
from milestone_packets import save


def prepare():
    names=[]
    paths=['src/defensive_knowledge.py','knowledge/defensive/incidents-adjudicated.json','knowledge/defensive/sources.json',
        'research/advanced-program/history/adjudication.json','research/advanced-program/history/venus-context-correction.json',
        'research/omni-resumed/responses/adv-knowledge-adjudication-review.txt']
    name='adv-retrieval-activation-review'
    registry=json.loads((ROOT/'knowledge/defensive/sources.json').read_bytes())
    def bind(path):return {'path':path,'sha256':sha256((ROOT/path).read_bytes()).hexdigest()}
    preview={'schema':1,'decision':'accept_bounded','files':[bind('knowledge/defensive/incidents-adjudicated.json')],
        'sources':registry['sources'],'source_registry':bind('knowledge/defensive/sources.json'),
        'implementation':bind('src/defensive_knowledge.py'),'review_id':name,
        'review_policy':'Actual review packet, response and receipt must be pinned after this independent assignment; receipt must be completed. Preview is not activation.'}
    put(ROOT/'research/advanced-program/history/index-preview.json',encoded(preview))
    names.append(save(name,'omni2',
        'ROLE: final retrieval activation integration reviewer. This is a distinct final binding/source-change review after the earlier semantic subset review, whose dispatch remains INCOMPLETE. Do not reclassify earlier dispatch. It returned advisory acceptance of42 exact source-attributed records after four semantic corrections; read supplied response/records. Current code additionally validates provider/model/authorization/id and exact review artifact paths. Index preview now includes exact files, source registry and implementation hash. Check activation can require a completed final receipt and bind precisely the reviewed artifacts; no incomplete receipt may activate retrieval. Verify 32 default eligible records, secondary opt-in and unresolved exclusion, citations/filter semantics, controlled malformed errors and no raw archive. Return compact JSON decisions.acceptance accept_bounded/reject/incomplete, blockers[], scope; maximum650 words. Acceptance concerns final integration plus the previously fully reviewed subset, not comprehensive source history or implementation truth. No tools/execution.',
        [*paths,'research/advanced-program/history/index-preview.json']))
    return names


if __name__=='__main__':print(json.dumps({'prepared':prepare()}))
