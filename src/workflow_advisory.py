"""Prepare cited AI evidence packets and keep opinions outside deterministic conclusions."""
from hashlib import sha256
import json

from foundation import Blocked
import verification


STATES = {'satisfied', 'violated', 'incomplete', 'unsupported', 'not_applicable'}


def packet(result):
    facts = {}
    for index, check in enumerate(result['analysis']['checks'], 1):
        facts[f'E{index}'] = {key: check[key] for key in ('id', 'purpose', 'evidence_kind', 'status', 'unit',
            'left', 'right', 'comparison', 'reason', 'observations', 'assumptions', 'limit') if key in check}
    return {'schema': 1, 'workflow': result['id'], 'assessment_sha256': result['assessment_sha256'],
            'rules': 'Review only these supplied observations. Cite original facts. Keep runtime, static, model and proof scope distinct. '
                     'Return JSON with assessment_sha256, items [{check,status,refs,explanation,remediation}], '
                     'and production_assurance="not_established". Abstain with incomplete or unsupported where evidence is missing. '
                     'A suggested repair is unvalidated until a separately approved implementation and reference check pass.',
            'facts': facts, 'unassessed': result['conclusion']['unassessed'],
            'deterministic_conclusion': result['conclusion'], 'tools_available': [], 'repository_access': False}


def review(result, opinion):
    verification.fields(opinion, ('assessment_sha256', 'items', 'production_assurance'))
    if (opinion['assessment_sha256'] != result['assessment_sha256']
            or opinion['production_assurance'] != 'not_established' or type(opinion['items']) is not list):
        raise Blocked('opinion_assessment_binding_mismatch')
    facts = packet(result)['facts']
    by_check = {row['id']: row for row in result['analysis']['checks']}
    seen = set()
    contradictions, rows = [], []
    for item in opinion['items']:
        verification.fields(item, ('check', 'status', 'refs', 'explanation', 'remediation'))
        if (not isinstance(item['check'], str) or item['check'] not in by_check or item['check'] in seen
                or not isinstance(item['status'], str) or item['status'] not in STATES
                or type(item['refs']) is not list or not all(isinstance(ref, str) for ref in item['refs'])
                or len(item['refs']) != len(set(item['refs']))
                or not verification.description(item['explanation'])
                or not verification.description(item['remediation'])):
            raise Blocked('invalid_advisory_item')
        seen.add(item['check'])
        if not item['refs'] or any(ref not in facts or facts[ref]['id'] != item['check'] for ref in item['refs']):
            raise Blocked('opinion_citation_mismatch')
        agrees = item['status'] == by_check[item['check']]['status']
        if not agrees:
            contradictions.append({'check': item['check'], 'deterministic': by_check[item['check']]['status'], 'opinion': item['status']})
        rows.append(dict(item, agrees_with_recorded_comparison=agrees, remediation_validation='not_executed'))
    return {'schema': 1, 'status': 'contradictions' if contradictions else 'recorded_advisory',
            'workflow': result['id'], 'assessment_sha256': result['assessment_sha256'],
            'opinion_sha256': sha256(json.dumps(opinion, sort_keys=True).encode()).hexdigest(),
            'items': rows, 'contradictions': contradictions, 'unreviewed_checks': sorted(by_check.keys() - seen),
            'authority': 'separate_opinion; deterministic evidence and conclusions remain unchanged'}


def record(queue, result):
    queue.db.execute('''CREATE TABLE IF NOT EXISTS product_advisory(
        workflow TEXT NOT NULL, assessment_sha256 TEXT NOT NULL, opinion_sha256 TEXT NOT NULL,
        record TEXT NOT NULL, PRIMARY KEY(workflow,assessment_sha256,opinion_sha256))''')
    raw = json.dumps(result, sort_keys=True)
    keys = (result['workflow'], result['assessment_sha256'], result['opinion_sha256'])
    existing = queue.db.execute('SELECT record FROM product_advisory WHERE workflow=? AND assessment_sha256=? AND opinion_sha256=?', keys).fetchone()
    if existing:
        if existing[0] != raw:
            raise Blocked('advisory_record_changed')
    else:
        queue.db.execute('INSERT INTO product_advisory VALUES(?,?,?,?)', (*keys, raw))
    return result
