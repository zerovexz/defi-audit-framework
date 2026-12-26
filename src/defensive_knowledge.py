"""Retrieve source-checked defensive records without exposing raw archive prose or grading labels."""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from math import log
import re

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields

INDEX='knowledge/defensive/index.json'
STOPS=set('a an the of to in on for from and or with without is are was were be by as it this that under across after before'.split())
ALIASES={'prices':'price','pricing':'price','assets':'asset','reserves':'reserve','liabilities':'liability',
    'tokens':'token','signatures':'signature','balances':'balance','fees':'fee','rounds':'rounding',
    'rounding':'rounding','withdrawals':'withdrawal','claims':'claim','accounts':'account',
    'privileges':'authorization','permissions':'authorization','reentrant':'reentrancy',
    'precision':'rounding','solvency':'health','loans':'loan','flashloan':'temporary','flash':'temporary'}
ATTRIBUTIONS={'primary_reported','technical_reported','secondary_reported','unresolved','primary_standard','mathematical_reference'}


def tokens(text):
    return [ALIASES.get(word,word) for word in re.findall(r'[a-z0-9]+',text.casefold()) if word not in STOPS]


def normalized(text):return ' '.join(text.split())


def pinned(root,binding,limit):
    if (type(binding) is not dict or not {'path','sha256'}<=set(binding) or set(binding)-{'path','sha256','bytes'} or type(binding['path']) is not str
            or not 1<=len(binding['path'])<=240 or type(binding['sha256']) is not str
            or not re.fullmatch(r'[0-9a-f]{64}',binding['sha256'])):raise Blocked('defensive_knowledge_invalid_binding')
    raw=bounded_read(local_path(root,binding['path']),limit)
    if sha256(raw).hexdigest()!=binding['sha256']:raise Blocked('defensive_knowledge_source_changed')
    if 'bytes' in binding and (type(binding['bytes']) is not int or binding['bytes']!=len(raw)):
        raise Blocked('defensive_knowledge_source_size_changed')
    return raw


def _load(root):
    index=json.loads(bounded_read(local_path(root,INDEX),65536),object_pairs_hook=unique_fields)
    if (type(index.get('schema')) is not int or index['schema']!=1 or index.get('decision')!='accept_bounded'
            or type(index.get('files')) is not list or not 1<=len(index['files'])<=24):
        raise Blocked('defensive_knowledge_review_required')
    review=index['review']
    response_raw=pinned(root,review['response'],131072)
    response=json.loads(response_raw,object_pairs_hook=unique_fields)
    receipt=json.loads(pinned(root,review['receipt'],65536),object_pairs_hook=unique_fields)
    packet_raw=pinned(root,review['packet'],512*1024)
    packet=json.loads(packet_raw,object_pairs_hook=unique_fields)
    implementation=index['implementation']
    reviewed_implementation=packet['files'].get(implementation['path'])
    if (implementation['path']!='src/defensive_knowledge.py' or not reviewed_implementation
            or reviewed_implementation['sha256']!=implementation['sha256']):raise Blocked('defensive_knowledge_unreviewed_implementation')
    pinned(root,implementation,32768)
    if (receipt['status']!='completed' or receipt['response_sha256']!=sha256(response_raw).hexdigest()
            or receipt['packet_sha256']!=sha256(packet_raw).hexdigest()
            or receipt['id']!=review['id'] or packet['id']!=review['id']
            or receipt['model']!='gpt-6.1-sol' or receipt['provider'] not in ('openai','omni2')
            or packet['provider']!=receipt['provider'] or receipt['endpoint']!='https://sub.omniai.cc/v1'
            or review['receipt']['path']!='research/omni-resumed/receipts/'+review['id']+'.json'
            or review['packet']['path']!='research/omni-resumed/packets/'+review['id']+'.json'
            or review['response']['path']!='research/omni-resumed/responses/'+review['id']+'.txt'
            or receipt['authorization_sha256']!=sha256(bounded_read(local_path(root,'research/omni-resumed/authorization.json'),8192)).hexdigest()
            or response.get('decisions',{}).get('acceptance')!='accept_bounded'):
        raise Blocked('defensive_knowledge_review_veto')
    registry_binding=index['source_registry']
    registry=json.loads(pinned(root,registry_binding,65536),object_pairs_hook=unique_fields)
    reviewed_registry=packet['files'].get(registry_binding['path'])
    if (not reviewed_registry or reviewed_registry['sha256']!=registry_binding['sha256']
            or type(registry.get('schema')) is not int or registry['schema']!=1
            or registry['sources']!=index['sources']):raise Blocked('defensive_knowledge_unreviewed_source_registry')
    sources={row['id']:row for row in index['sources']}
    if len(sources)!=len(index['sources']):raise Blocked('defensive_knowledge_duplicate_source')
    for identity,source in sources.items():
        if sha256(source['url'].encode()).hexdigest()[:20]!=identity:raise Blocked('defensive_knowledge_source_identity_changed')
    records=[];seen=set()
    for binding in index['files']:
        raw=pinned(root,binding,256*1024)
        reviewed=packet['files'].get(binding['path'])
        if not reviewed or reviewed['sha256']!=binding['sha256']:raise Blocked('defensive_knowledge_unreviewed_records')
        document=json.loads(raw,object_pairs_hook=unique_fields)
        if type(document.get('schema')) is not int or document['schema']!=1:raise Blocked('defensive_knowledge_schema')
        for row in document['records']:
            validate_record(root,row,sources)
            if row['id'] in seen:raise Blocked('defensive_knowledge_duplicate_record')
            seen.add(row['id']);records.append(row)
    if not records or len(records)>1024:raise Blocked('defensive_knowledge_record_limit')
    return index,records,sources


def load(root):
    try:return _load(root)
    except Blocked:raise
    except (OSError,ValueError,TypeError,KeyError,AttributeError,UnicodeError,RecursionError,IndexError):
        raise Blocked('defensive_knowledge_invalid_document') from None


def validate_record(root,row,sources):
    fields={'id','incident_date','title','environment','protocol_family','root_cause','attribution',
        'failed_guarantee','assumptions','remediation','defensive_requirements','standards','citations','limitations','existing_evidence'}
    if type(row) is not dict or set(row)!=fields or not re.fullmatch(r'[a-z][a-z0-9-]{2,79}',row['id']):
        raise Blocked('defensive_knowledge_invalid_record')
    if row['attribution'] not in ATTRIBUTIONS:raise Blocked('defensive_knowledge_invalid_attribution')
    if row['incident_date'] is not None:date.fromisoformat(row['incident_date'])
    for key in ('title','failed_guarantee'):
        if type(row[key]) is not str or not 1<=len(row[key])<=1200:raise Blocked('defensive_knowledge_missing_requirement')
    for key in ('environment','protocol_family','assumptions','defensive_requirements','standards','limitations','existing_evidence'):
        if type(row[key]) is not list or len(row[key])>32 or any(type(value) is not str or len(value)>1200 for value in row[key]):
            raise Blocked('defensive_knowledge_invalid_list')
    if row['root_cause'] is not None and (type(row['root_cause']) is not str or len(row['root_cause'])>1600):
        raise Blocked('defensive_knowledge_invalid_root_cause')
    if (type(row['remediation']) is not dict or set(row['remediation'])!={'status','text'}
            or row['remediation']['status'] not in ('documented','derived','unavailable')):
        raise Blocked('defensive_knowledge_invalid_remediation')
    remediation=row['remediation']
    if (remediation['status']=='unavailable' and remediation['text'] is not None
            or remediation['status']!='unavailable' and (type(remediation['text']) is not str or not 1<=len(remediation['text'])<=1600)):
        raise Blocked('defensive_knowledge_remediation_text_mismatch')
    if type(row['citations']) is not list or not 1<=len(row['citations'])<=12:
        raise Blocked('defensive_knowledge_missing_citation')
    fields_cited=set()
    for citation in row['citations']:
        if (type(citation) is not dict or set(citation)!={'source_id','field','quote'} or citation['source_id'] not in sources
                or citation['field'] not in fields):
            raise Blocked('defensive_knowledge_invalid_citation')
        source=sources[citation['source_id']]
        quote=citation['quote']
        text=pinned(root,source['text'],512*1024).decode('utf-8')
        if type(quote) is not str or not 12<=len(quote)<=400 or normalized(quote) not in normalized(text):
            raise Blocked('defensive_knowledge_quote_not_in_source')
        fields_cited.add(citation['field'])
    if row['root_cause'] and 'root_cause' not in fields_cited:raise Blocked('defensive_knowledge_uncited_root_cause')
    if row['incident_date'] and 'incident_date' not in fields_cited:raise Blocked('defensive_knowledge_uncited_incident_date')
    if row['remediation']['status']=='documented' and 'remediation' not in fields_cited:
        raise Blocked('defensive_knowledge_uncited_remediation')
    return row


def search(root,question,*,environment=None,family=None,limit=5,include_secondary=False):
    if (type(question) is not str or not 1<=len(question)<=800 or type(limit) is not int or not 1<=limit<=8
            or type(include_secondary) is not bool):raise Blocked('invalid_defensive_knowledge_query')
    index,records,sources=load(root)
    eligible=[row for row in records if row['attribution']!='unresolved'
        and (include_secondary or row['attribution']!='secondary_reported')
        and (environment is None or environment in row['environment'])
        and (family is None or family in row['protocol_family'])]
    keys=set(tokens(question))
    documents={row['id']:Counter(tokens(' '.join([row['title'],row['root_cause'] or '',row['failed_guarantee'],
        *row['assumptions'],*row['defensive_requirements'],*row['protocol_family']]))) for row in eligible}
    frequency=Counter(word for document in documents.values() for word in document)
    average=sum(sum(document.values()) for document in documents.values())/max(1,len(documents))
    ranked=[]
    for row in eligible:
        document=documents[row['id']];matches=keys&document.keys()
        if len(matches)<2:continue
        length=sum(document.values());score=0
        for word in matches:
            count=document[word];idf=log(1+(len(documents)-frequency[word]+0.5)/(frequency[word]+0.5))
            score+=idf*(count*2.2)/(count+1.2*(0.25+0.75*length/max(1,average)))
        ranked.append(dict(row,score=round(score,8),matched_terms=sorted(matches),
            citations=[dict(citation,url=sources[citation['source_id']]['url'],source_sha256=sources[citation['source_id']]['text']['sha256'])
                for citation in row['citations']],fact_scope='source_attributed_defensive_record',
            hypotheses=[],implementation_assurance='not_established_by_retrieval'))
    ranked.sort(key=lambda row:(-row['score'],row['id']))
    return {'schema':1,'status':'matched' if ranked else 'no_supported_source','records':ranked[:limit],
        'method':'deterministic_bm25_with_explicit_filters','network':False,'raw_archive_included':False,
        'record_count':len(records),'eligible_count':len(eligible),'review':index['review']['id'],
        'limitations':'Cited source attribution and derived requirements only; retrieval neither trains the model nor establishes an implementation verdict.'}
