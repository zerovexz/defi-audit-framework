"""Optional reviewed supplemental retrieval; the original trusted loader stays unchanged."""
from collections import Counter
from hashlib import sha256
import json
from math import log

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields
import defensive_knowledge as base
import history_curation

INDEX='knowledge/defensive/supplements-batch4-index.json'
PAYLOAD='knowledge/defensive/supplements-batch4-payload.json'
IMPLEMENTATION='src/curated_history.py'
DEPENDENCIES={'src/history_curation.py','src/foundation.py','src/package_gate.py'}


def _json(raw):
    return json.loads(raw,object_pairs_hook=unique_fields)


def _review(root, reference, decision):
    ident=reference['id']
    for key,folder,extension in (('packet','packets','json'),('receipt','receipts','json'),('response','responses','txt')):
        if reference[key]['path']!='research/omni-resumed/'+folder+'/'+ident+'.'+extension:
            raise Blocked('supplement_review_identity')
    packet_raw=base.pinned(root,reference['packet'],512*1024)
    response_raw=base.pinned(root,reference['response'],131072)
    packet=_json(packet_raw)
    receipt=_json(base.pinned(root,reference['receipt'],65536))
    response=_json(response_raw)
    if (receipt['id']!=ident or packet['id']!=ident or receipt['status']!='completed'
            or receipt['model']!='gpt-6.1-sol' or receipt['provider'] not in ('openai','omni2')
            or receipt['provider']!=packet['provider'] or receipt['endpoint']!='https://sub.omniai.cc/v1'
            or receipt['packet_sha256']!=sha256(packet_raw).hexdigest()
            or receipt['response_sha256']!=sha256(response_raw).hexdigest()
            or receipt['authorization_sha256']!=sha256(bounded_read(local_path(root,'research/omni-resumed/authorization.json'),8192)).hexdigest()
            or response.get('decisions',{}).get('acceptance')!='accept_bounded'
            or response['decisions'].get(decision)!='accept_bounded' or response.get('blockers')):
        raise Blocked('supplement_review_veto')
    return packet,response


def _load(root):
    index=_json(bounded_read(local_path(root,INDEX),65536))
    if index.get('schema')!=1 or index.get('decision')!='accept_bounded':
        raise Blocked('supplement_activation_review_required')
    packet,_=_review(root,index['review'],'supplemental_retrieval')
    for binding in (index['payload'],index['implementation']):
        if packet['files'].get(binding['path'],{}).get('sha256')!=binding['sha256']:
            raise Blocked('supplement_unreviewed_binding')
    if index['payload']['path']!=PAYLOAD or index['implementation']['path']!=IMPLEMENTATION:
        raise Blocked('supplement_unreviewed_implementation')
    base.pinned(root,index['implementation'],32768)
    dependencies=index['dependencies']
    if (type(dependencies) is not list or len(dependencies)!=len(DEPENDENCIES)
            or {d.get('path') for d in dependencies if type(d) is dict}!=DEPENDENCIES):
        raise Blocked('supplement_required_dependency_set')
    for dependency in dependencies:
        if packet['files'].get(dependency['path'],{}).get('sha256')!=dependency['sha256']:
            raise Blocked('supplement_unreviewed_dependency')
        base.pinned(root,dependency,65536)
    payload=_json(base.pinned(root,index['payload'],65536))
    rows=[]
    for entry in payload['supplements']:
        publication=_json(base.pinned(root,entry['publication'],512*1024))
        if publication['status']!='accepted_source_attributed_supplement' or publication['independent_acceptance'] is not True:
            raise Blocked('supplement_publication_unaccepted')
        reviewed_packet,response=_review(root,publication['review'],entry['review_decision'])
        proposal=publication['proposal']
        if reviewed_packet['files'].get(proposal['path'],{}).get('sha256')!=proposal['sha256']:
            raise Blocked('supplement_proposal_not_reviewed')
        proposed=_json(base.pinned(root,proposal,512*1024))
        original=proposed['records'] if entry['format']=='early' else proposed['document']['records']
        if original!=publication['records']:
            raise Blocked('supplement_records_substituted')
        field='candidate' if entry['format']=='early' else 'id'
        ids={r[field] for r in original}
        if (len(ids)!=len(original) or len(response['records'])!=len(ids)
                or {r[field] for r in response['records']}!=ids
                or any(r['decision']!='accept_bounded' or r['corrections'] for r in response['records'])):
            raise Blocked('supplement_record_decisions')
        if entry['format']=='early':
            ledger=_json(base.pinned(root,entry['source_ledger'],65536))
            sources={r['id']:r['fetch'] for r in ledger['candidates'] if r['fetch']['status']=='retained'}
            for row in original:
                source=sources[row['candidate']]
                text=base.pinned(root,source['text'],512*1024).decode('utf-8').splitlines()
                if row['evidence']['file']!=source['text']['path'] or row['quote'] not in text[row['evidence']['quote_line']-1]:
                    raise Blocked('supplement_early_quote')
                rows.append({'id':'early:'+row['candidate'],'incident_key':row['incident_id'],
                    'title':row['candidate'],'attribution':row['attribution_class'],
                    'environment':[row['observed_environment']], 'fields':row,
                    'text':' '.join([row['mechanism'],row['observed_environment'],row['inferred_failed_guarantee'],row['inferred_requirement']]),
                    'citations':[{'url':source['url'],'quote':row['quote'],'source':source['text'],'line':row['evidence']['quote_line']}],
                    'limits':[row['limitations_confidence'],row['durable_fix']], 'publication':entry['publication']})
        elif entry['format']=='typed':
            sources={r['id']:r for r in publication['sources']}
            if publication['sources']!=proposed['sources']:
                raise Blocked('supplement_source_registry_substituted')
            history_curation.validate(root,{'schema':1,'records':original},sources)
            for row in original:
                citations=[]
                for claim in row['fields'].values():
                    for cited in claim['citations']:
                        source=sources[cited['source_id']]
                        citations.append(dict(cited,url=source['url'],source=source['text']))
                rows.append({'id':'bulk:'+row['id'],'incident_key':row['incident_key'],'title':row['title'],
                    'attribution':row['attribution'], 'environment':[row['fields']['environment']['value']] if row['fields']['environment']['value'] else [],
                    'fields':row['fields'],'text':' '.join(c['value'] or '' for c in row['fields'].values()),
                    'citations':citations,'limits':row['limitations'],'publication':entry['publication']})
        else:
            raise Blocked('supplement_unknown_format')
    return index,rows


def load(root):
    try:
        return _load(root)
    except Blocked:
        raise
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError,UnicodeError):
        raise Blocked('supplement_invalid_document') from None


def search(root,question,*,limit=5,include_secondary=False,environment=None):
    if type(question) is not str or not 1<=len(question)<=800 or type(limit) is not int or not 1<=limit<=8 or type(include_secondary) is not bool:
        raise Blocked('supplement_query_shape')
    original_index,current,original_sources=base.load(root)
    index,supplements=load(root)
    originals=[]
    for r in current:
        originals.append({'id':'base:'+r['id'],'incident_key':r['id'],'title':r['title'],'attribution':r['attribution'],
            'environment':r['environment'],'fields':r,'text':' '.join([r['title'],r['root_cause'] or '',r['failed_guarantee'],*r['defensive_requirements']]),
            'citations':[dict(c,url=original_sources[c['source_id']]['url'],source=original_sources[c['source_id']]['text']) for c in r['citations']],
            'limits':r['limitations'],'publication':{'path':base.INDEX,'review':original_index['review']['id']}})
    records=originals+supplements
    eligible=[r for r in records if r['attribution']!='unresolved' and (include_secondary or r['attribution']!='secondary_reported')
              and (environment is None or environment in r['environment'])]
    documents={r['id']:Counter(base.tokens(r['text'])) for r in eligible}
    frequency=Counter(word for document in documents.values() for word in document)
    average=sum(sum(d.values()) for d in documents.values())/max(1,len(documents))
    query=set(base.tokens(question));ranked=[]
    for r in eligible:
        doc=documents[r['id']];matched=query&doc.keys()
        if len(matched)<2:continue
        score=0
        for word in matched:
            score+=log(1+(len(documents)-frequency[word]+.5)/(frequency[word]+.5))*doc[word]*2.2/(doc[word]+1.2*(.25+.75*sum(doc.values())/max(1,average)))
        ranked.append(dict(r,score=round(score,8),matched_terms=sorted(matched),fact_scope='source_attributed_defensive_record',
            implementation_assurance='not_established_by_retrieval'))
    ranked.sort(key=lambda r:(-r['score'],r['id']))
    # Collapse only explicitly shared incident keys in this selected context; keep all source records.
    selected=[];by_key={}
    for row in ranked:
        if row['incident_key'] in by_key:
            by_key[row['incident_key']]['additional_source_records'].append(row)
        elif len(selected)<limit:
            grouped=dict(row,additional_source_records=[])
            by_key[row['incident_key']]=grouped;selected.append(grouped)
    return {'schema':1,'status':'matched' if selected else 'no_supported_source','records':selected,
        'record_count':len(records),'supplemental_source_records':len(supplements),'eligible_count':len(eligible),
        'method':'review_gated_bm25_explicit_incident_keys','review':index['review']['id'],'network':False,
        'limits':['Source-attributed knowledge and inferred requirements only, no detection improvement claim.',
                  'Explicit duplicate keys collapse context; cross-batch incident identity remains unconfirmed unless explicitly shared.',
                  'Environment filters use exact stored labels; unknown environments are not silently inferred.']}
