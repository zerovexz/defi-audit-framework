"""Pure reconciliation of supplied records; no file access or execution."""
from copy import deepcopy
import json
import re

_Q = 'id requirement scope assumptions unsupported'
_O = ('id question method kind status claim witness evidence dependencies '
      'source_bound spec_bound')
_KINDS = {'runtime', 'static', 'model', 'ai', 'historical'}
_STATUSES = {'pass', 'violation', 'incomplete', 'unsupported', 'observation'}
_ADVISORY = {'ai', 'historical'}
_FIELDS = ('confirmed_discrepancies', 'observations', 'advisory_observations',
           'conflicts', 'duplicate_groups', 'dependency_overlap',
           'evidence_overlap', 'untested')


def _shape(value, keys, label):
    if type(value) is not dict or set(value) != set(keys.split()):
        raise ValueError(label + ': invalid object shape')


def _text(value, maximum, label, blank=False):
    if (type(value) is not str or len(value) > maximum
            or (not blank and not value.strip())):
        raise ValueError(label + ': invalid text')


def _sequence(value, maximum, label):
    if type(value) is not list or len(value) > maximum:
        raise ValueError(label + ': invalid list')
    return value


def _strings(value, maximum, width, label):
    for item in _sequence(value, maximum, label):
        _text(item, width, label)


def _validate(observations, questions):
    qids, oids = set(), set()
    for q in _sequence(questions, 128, 'questions'):
        _shape(q, _Q, 'question')
        _text(q['id'], 128, 'question.id')
        if q['id'] in qids:
            raise ValueError('duplicate question ID')
        qids.add(q['id'])
        for field in ('requirement', 'scope'):
            _text(q[field], 4096, 'question.' + field)
        for field in ('assumptions', 'unsupported'):
            _strings(q[field], 32, 4096, 'question.' + field)
    for row in _sequence(observations, 1024, 'observations'):
        _shape(row, _O, 'observation')
        for field in ('id', 'question', 'method'):
            _text(row[field], 128, 'observation.' + field)
        if row['id'] in oids:
            raise ValueError('duplicate observation ID')
        oids.add(row['id'])
        if row['question'] not in qids:
            raise ValueError('unknown question')
        for field, allowed in (('kind', _KINDS), ('status', _STATUSES)):
            _text(row[field], 32, 'observation.' + field)
            if row[field] not in allowed:
                raise ValueError('invalid ' + field)
        _text(row['claim'], 4096, 'observation.claim')
        if row['witness'] is not None:
            _text(row['witness'], 4096, 'observation.witness', blank=True)
        for field in ('source_bound', 'spec_bound'):
            if type(row[field]) is not bool:
                raise ValueError(field + ': expected boolean')
        _strings(row['dependencies'], 32, 128, 'dependencies')
        for pin in _sequence(row['evidence'], 16, 'evidence'):
            _shape(pin, 'path sha256', 'evidence binding')
            _text(pin['path'], 512, 'evidence.path')
            _text(pin['sha256'], 64, 'evidence.sha256')
            if re.fullmatch(r'[0-9a-f]{64}', pin['sha256']) is None:
                raise ValueError('evidence.sha256: expected lowercase SHA-256')


def _ids(rows, status=None):
    return [oid for row in rows if status is None or row['status'] == status
            for oid in row['original_ids']]


def _gaps(row):
    if row['kind'] != 'runtime' or row['status'] not in {'pass', 'violation'}:
        return []
    return [name for name, present in (
        ('source_binding_missing', row['source_bound']),
        ('specification_binding_missing', row['spec_bound']),
        ('original_evidence_binding_missing', bool(row['evidence'])),
        ('runtime_witness_missing', bool(row['witness'] and row['witness'].strip())))
        if not present]


def _classification(row):
    kind = row['kind']
    if kind in _ADVISORY:
        return 'advisory_only'
    if kind == 'model':
        return 'model_observation_not_source_proof'
    if kind == 'static':
        return 'static_observation_only'
    if row['status'] in {'pass', 'violation'} and not _gaps(row):
        return ('confirmed_source_discrepancy' if row['status'] == 'violation'
                else 'bounded_checked_behavior')
    return 'unconfirmed_runtime_observation'


def _partition(rows):
    return {'methods': sorted({row['method'] for row in rows}),
            'original_ids': _ids(rows)}


def _overlap(rows, question, evidence=False):
    groups, result = {}, []
    for row in rows:
        keys = ({(pin['path'], pin['sha256']) for pin in row['evidence']}
                if evidence else set(row['dependencies']))
        for key in keys:
            groups.setdefault(key, []).append(row)
    for key, group in sorted(groups.items()):
        if len(_ids(group)) < 2:
            continue
        primary = [r for r in group if r['kind'] not in _ADVISORY]
        advisory = [r for r in group if r['kind'] in _ADVISORY]
        binding = ({'evidence': {'path': key[0], 'sha256': key[1]}}
                   if evidence else {'dependency': key})
        result.append(dict(binding, question=question, original_ids=_ids(group),
                           assessment=_partition(primary), advisory=_partition(advisory),
                           independent=False))
    return result


def _gap(question, reason, ids, **detail):
    return dict(question=question['id'], scope=question['scope'], reason=reason,
                original_ids=list(ids), **detail)


def _summarize(question, rows, original_ids):
    qid = question['id']
    primary = [row for row in rows if row['kind'] not in _ADVISORY]
    advisory = [row for row in rows if row['kind'] in _ADVISORY]
    confirmed = [r for r in primary
                 if r['classification'] == 'confirmed_source_discrepancy']
    bounded = [r for r in primary if r['classification'] == 'bounded_checked_behavior']
    passes, violations = _ids(rows, 'pass'), _ids(rows, 'violation')
    primary_pass, primary_violation = _ids(primary, 'pass'), _ids(primary, 'violation')
    assessment_conflict = bool(primary_pass and primary_violation)
    conflicts = []
    if passes and violations:
        conflicts.append({'question': qid, 'pass_ids': passes,
                          'violation_ids': violations,
                          'affects_assessment_status': assessment_conflict,
                          'assessment_pass_ids': primary_pass,
                          'assessment_violation_ids': primary_violation,
                          'advisory_pass_ids': _ids(advisory, 'pass'),
                          'advisory_violation_ids': _ids(advisory, 'violation')})
    untested = [_gap(question, 'declared_unsupported', [], detail=item)
                for item in question['unsupported']]
    for row in primary:
        if row['status'] in {'incomplete', 'unsupported'}:
            untested.append(_gap(question, 'recorded_' + row['status'],
                                 row['original_ids']))
        elif row['qualification_gaps']:
            untested.append(_gap(question, 'unqualified_runtime_result',
                                 row['original_ids'], missing=row['qualification_gaps']))
    if not confirmed and not bounded:
        runtime_ids = _ids([r for r in primary if r['kind'] == 'runtime'])
        untested.append(_gap(question, 'no_bound_runtime_result', runtime_ids))
    if assessment_conflict:
        status = 'conflict'
    elif confirmed:
        status = 'confirmed_discrepancies'
    elif untested:
        status = 'incomplete'
    elif bounded:
        status = 'bounded_checks_passed'
    else:
        status = 'observations_only'
    return dict(deepcopy(question), status=status, coverage='bounded_records_only',
                original_ids=original_ids, confirmed_discrepancies=confirmed,
                observations=primary, advisory_observations=advisory, conflicts=conflicts,
                duplicate_groups=[{'question': qid, 'original_ids': r['original_ids']}
                                  for r in rows if len(r['original_ids']) > 1],
                dependency_overlap=_overlap(rows, qid),
                evidence_overlap=_overlap(rows, qid, evidence=True),
                independence='not_established', untested=untested)


def reconcile(observations, questions):
    """Return JSON-compatible records without mutating inputs.

    Limits: 128 questions, 1024 observations; text 4096 characters, IDs/methods
    128, paths 512; 32 assumptions/unsupported entries/dependencies, 16 pins.
    Pins require lowercase SHA-256 syntax. Paths are inert labels. Duplicate
    equality ignores only ID and dictionary key order, not list order.
    Runtime confirmation uses asserted provenance, not independently verified
    execution. Neither pass results nor empty unsupported lists prove coverage.
    """
    _validate(observations, questions)
    normalized = {}
    for source in observations:
        body = {key: value for key, value in source.items() if key != 'id'}
        key = json.dumps(body, sort_keys=True, ensure_ascii=True)
        if key in normalized:
            normalized[key]['original_ids'].append(source['id'])
            continue
        row = deepcopy(source)
        row['original_ids'] = [source['id']]
        row['classification'] = _classification(row)
        row['qualification_gaps'] = _gaps(row)
        normalized[key] = row
    summaries = []
    for question in questions:
        rows = [r for r in normalized.values() if r['question'] == question['id']]
        ids = [r['id'] for r in observations if r['question'] == question['id']]
        summaries.append(_summarize(question, rows, ids))
    statuses = {q['status'] for q in summaries}
    fallback = ('bounded_checks_passed' if statuses == {'bounded_checks_passed'}
                else 'observations_only' if summaries else 'incomplete')
    status = next((s for s in ('conflict', 'confirmed_discrepancies', 'incomplete')
                   if s in statuses), fallback)
    result = {'schema': 1, 'status': status, 'questions': summaries,
              'original_ids': [row['id'] for row in observations],
              'production_assurance': 'not_established',
              'independence': 'not_established',
              'limits': ['Supplied record assertions only; pins are syntax-checked, not verified.',
                         'Passes describe bounded behavior, not complete coverage or security.',
                         'No inference of root cause, specification error, or recorder error.',
                         'Dependency absence does not establish independence.']}
    result.update({field: [item for q in summaries for item in q[field]]
                   for field in _FIELDS})
    return result
