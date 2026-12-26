"""Claim-level curation contracts for substantial offline source batches.

This module never changes the trusted retrieval index or executes source content.
Exact quotes prove textual support only; independent review supplies semantic review.
"""
from hashlib import sha256
import json
import re

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields

FIELDS = ('architecture', 'environment', 'root_cause', 'failed_guarantee', 'accounting_assumptions',
          'language_runtime', 'defensive_requirements', 'remediation', 'regression_principles', 'verification_methods')
KINDS = {'observed', 'derived', 'inferred', 'assumed', 'unknown'}


def pinned(root, row, limit=3*1024*1024):
    if type(row) is not dict or set(row) != {'path', 'sha256'} or not re.fullmatch('[0-9a-f]{64}', row.get('sha256', '')):
        raise Blocked('curation_binding_shape')
    raw = bounded_read(local_path(root, row['path']), limit)
    if sha256(raw).hexdigest() != row['sha256']:
        raise Blocked('curation_binding_changed')
    return raw


def validate(root, document, sources):
    if type(document) is not dict or document.get('schema') != 1 or type(document.get('records')) is not list:
        raise Blocked('curation_document_shape')
    ids, citations, cache = set(), 0, {}
    for record in document['records']:
        required = {'id', 'incident_key', 'title', 'reported_date', 'attribution', 'fields', 'limitations', 'source_ids'}
        if type(record) is not dict or set(record) != required or not re.fullmatch('[a-z][a-z0-9-]{2,99}', record['id']) or record['id'] in ids:
            raise Blocked('curation_record_shape')
        ids.add(record['id'])
        if record['attribution'] not in ('primary_reported', 'technical_reported', 'secondary_reported', 'unresolved'):
            raise Blocked('curation_attribution')
        if (type(record['source_ids']) is not list or not record['source_ids'] or len(set(record['source_ids'])) != len(record['source_ids'])
                or any(i not in sources for i in record['source_ids'])):
            raise Blocked('curation_record_sources')
        if (type(record['fields']) is not dict or set(record['fields']) != set(FIELDS)
                or type(record['limitations']) is not list or not record['limitations']):
            raise Blocked('curation_fields_incomplete')
        for field, claim in record['fields'].items():
            if type(claim) is not dict or set(claim) != {'kind', 'value', 'citations', 'missing'} or claim['kind'] not in KINDS:
                raise Blocked('curation_claim_shape')
            if claim['kind'] == 'unknown':
                if claim['value'] is not None or not isinstance(claim['missing'], str) or not claim['missing'] or claim['citations']:
                    raise Blocked('curation_unknown_claim')
                continue
            if type(claim['value']) is not str or not 1 <= len(claim['value']) <= 1600 or not claim['citations'] or claim['missing'] is not None:
                raise Blocked('curation_claim_support_missing')
            if field in ('root_cause', 'remediation', 'environment', 'architecture', 'language_runtime') and claim['kind'] == 'assumed':
                raise Blocked('curation_assumed_fact')
            for citation in claim['citations']:
                if type(citation) is not dict or set(citation) != {'source_id', 'line', 'quote'} or citation['source_id'] not in record['source_ids']:
                    raise Blocked('curation_citation_source')
                ident = citation['source_id']
                if ident not in cache:
                    cache[ident] = pinned(root, sources[ident]['text']).decode('utf-8').splitlines()
                lines, number, quote = cache[ident], citation['line'], citation['quote']
                if (type(number) is not int or not 1 <= number <= len(lines) or type(quote) is not str
                        or not 12 <= len(quote) <= 300 or quote not in lines[number-1]):
                    raise Blocked('curation_exact_quote ' + record['id'] + '.' + field)
                citations += 1
    return {'records': len(ids), 'exact_citations': citations, 'semantic_support': 'Requires completed independent review.',
            'incident_truth_verified': False, 'retrieval_activation_authorized': False}


def contexts(root, document, sources):
    validate(root, document, sources)
    result = []
    for record in document['records']:
        for name, claim in record['fields'].items():
            for citation in claim['citations']:
                source = sources[citation['source_id']]
                lines = pinned(root, source['text']).decode('utf-8').splitlines()
                start, end = max(0, citation['line']-3), min(len(lines), citation['line']+3)
                result.append({'record': record['id'], 'field': name, 'claim': claim,
                    'source_id': source['id'], 'url': source['url'], 'source': source['text'],
                    'context': '\n'.join(f'{i+1}: {lines[i]}' for i in range(start, end))})
    return result


def load_json(raw):
    return json.loads(raw, object_pairs_hook=unique_fields)
