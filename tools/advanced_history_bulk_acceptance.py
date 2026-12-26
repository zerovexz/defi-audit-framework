"""Publish the exact corrected, independently accepted source-attributed batch."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'tools')]
from advanced_acceptances import binding, reviewed
from advanced_history_bulk import BASE
from foundation import Blocked
import history_curation
from package_preparation import encoded
from product_acceptance import put


def accept():
    name='adv-history-corrected-bulk-final-review'
    packet,response,review=reviewed(name)
    path=BASE/'corrected-proposal.json'
    proposal=json.loads(path.read_bytes())
    records=proposal['document']['records']
    ids={r['id'] for r in records}
    if (response['decisions'].get('bulk_supplements')!='accept_bounded' or response['blockers']
            or len(response['records'])!=len(ids) or {r['id'] for r in response['records']}!=ids
            or any(r['decision']!='accept_bounded' or r['corrections'] for r in response['records'])):
        raise Blocked('bulk_final_acceptance_incomplete')
    sources={r['id']:r for r in proposal['sources']}
    checked=history_curation.validate(ROOT,proposal['document'],sources)
    value={'schema':1,'status':'accepted_source_attributed_supplement','review':{'id':name,**review},
        'proposal':binding(path.relative_to(ROOT).as_posix()),'records':records,'sources':list(sources.values()),
        'source_records':len(records),'distinct_reported_incidents':len({r['incident_key'] for r in records}),
        'independent_acceptance':True,'retrieval_activation_authorized':False,'citation_validation':checked,
        'corrections':proposal['corrections'],'excluded':proposal['document']['unresolved'],
        'limits':response['limits']}
    put(BASE/'accepted-supplement.json',encoded(value))
    return {'publication':(BASE/'accepted-supplement.json').relative_to(ROOT).as_posix(),**checked}


if __name__=='__main__':
    print(json.dumps(accept()))
