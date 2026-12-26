"""Retain one explicit disposition per archive candidate, without inferring incident identity."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from package_preparation import encoded
from product_acceptance import put

BASE=ROOT/'research/advanced-program/history'


def title(value):return re.sub(r'[^a-z0-9]+','',value.casefold())


def build():
    candidates=[json.loads(line) for line in (BASE/'candidates-v2.jsonl').read_text(encoding='utf-8').splitlines()]
    corpus=json.loads((BASE/'corpus-v2.json').read_bytes())
    sources=json.loads((ROOT/'research/advanced-program/primary/index.json').read_bytes())['sources']
    by_title={};by_url={}
    for source in sources:
        by_url.setdefault(source['url'],[]).append(source)
        for anchor in source['archive_anchors']:by_title.setdefault(title(anchor['archive_title']),[]).append(source)
    proposal=json.loads((ROOT/'knowledge/defensive/incidents-adjudicated.json').read_bytes())['records']
    cited={}
    for record in proposal:
        for citation in record['citations']:cited.setdefault(citation['source_id'],set()).add(record['id'])
    duplicate={identity:group for group in corpus['exact_heading_date_duplicate_groups'] for identity in group}
    rows=[]
    for candidate in candidates:
        selected={source['id']:source for source in [*by_url.get(candidate['source']['url'],[]),*by_title.get(title(candidate['title']),[])]}
        state='unreviewed_archive_metadata'
        if candidate['id'] in duplicate:state='duplicate_heading_date_candidate_identity_unresolved'
        if selected:state='public_sources_retained' if any(row['status']=='retained' for row in selected.values()) else 'public_sources_unavailable_or_unsupported'
        if candidate['date_status'] in ('invalid_date','future_to_collection'):state='invalid_or_future_archive_date'
        rows.append({'id':candidate['id'],'title':candidate['title'],'reported_date':candidate['reported_date'],
            'reported_year':candidate['reported_date_text'][:4] if candidate['reported_date_text'] and re.match(r'^(19|20)\d{2}',candidate['reported_date_text']) else None,
            'archive_kind':candidate['kind'],'source':candidate['source'],'disposition':state,
            'duplicate_candidates':duplicate.get(candidate['id'],[]),'public_sources':[{'id':row['id'],'status':row['status'],
                'attributed_records_using_source':sorted(cited.get(row['id'],set()))} for row in selected.values()],
            'candidate_incident_identity_validated':False,
            'identity_limit':'A shared heading, date, or cited article does not establish this archive candidate matches an adjudicated incident.'})
    raw=b''.join(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()+b'\n' for row in rows)
    put(BASE/'candidate-dispositions-v2.jsonl',raw)
    record={'schema':1,'candidates':len(rows),'disposition_counts':dict(Counter(row['disposition'] for row in rows)),
        'reported_year_counts':dict(sorted(Counter(row['reported_year'] for row in rows if row['reported_year']).items())),
        'attribution_record_proposals':dict(Counter(row['attribution'] for row in proposal)),
        'all_archive_candidates_accounted_for':len(rows)==corpus['candidate_records'],
        'archive_modified':False,'archive_bodies_uploaded':False,'candidate_identity_automatically_confirmed':0,
        'ledger_sha256':sha256(raw).hexdigest(),
        'remaining':'All candidates without source adjudication remain explicitly unreviewed; metadata processing is complete, substantive historical validation is a reviewed subset.'}
    record['supersedes']='disposition-summary.json retained; nonnumeric date-label prefixes are now excluded from reported years.'
    put(BASE/'disposition-summary-v2.json',encoded(record));return record


if __name__=='__main__':print(json.dumps(build()))
