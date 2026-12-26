"""Independent bounded transition verification; no imports of runners or targets.

Policy JSON: schema=1, operations=[string], domains=[{path:[string], unit:string,
min:int, max:int}], conservation=[{id:string, unit:string, expected:int,
terms:[{path:[string], coefficient:int}]}]. Bounds are inclusive.
Every state leaf needs a domain. Conservation applies to every snapshot.
Pins must come from the caller's trusted evidence channel; hashes do not
establish authenticity. Independent-case status requires external review.
"""
from hashlib import sha256
import json
import re

MAX_BYTES = 131072
MAX_STEPS = 128
MAX_CASES = 64
NAME = re.compile(r'[a-z][a-z0-9_-]{0,63}')
DIGEST = re.compile(r'[0-9a-f]{64}')
CODES = {'conservation', 'domain', 'continuity', 'rollback'}


class _Fault(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code
        super().__init__(code)


def _need(condition, status, code):
    if not condition:
        raise _Fault(status, code)


def _keys(value, required):
    _need(type(value) is dict, 'malformed', 'object_required')
    _need(not set(required) - value.keys(), 'missing', 'required_field_missing')
    _need(set(value) == set(required), 'malformed', 'unexpected_field')


def _integer(value, bound=2**256):
    return type(value) is int and -bound < value < bound


def _name(value):
    return type(value) is str and NAME.fullmatch(value) is not None


def _path(value):
    _need(type(value) is list and 1 <= len(value) <= 8,
          'malformed', 'invalid_scalar_path')
    _need(all(type(x) is str and 1 <= len(x) <= 64 and x.isprintable()
              for x in value), 'malformed', 'invalid_scalar_path')
    return tuple(value)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, 'malformed', 'duplicate_json_key')
        result[key] = value
    return result


def _parse_int(text):
    _need(len(text) <= 79, 'unsupported', 'integer_limit')
    value = int(text)
    _need(_integer(value), 'unsupported', 'integer_limit')
    return value


def _float(text):
    raise _Fault('unsupported', 'noninteger_json_number')


def _constant(text):
    raise _Fault('malformed', 'nonstandard_json_constant')


def _load(data):
    _need(data is not None, 'missing', 'json_input_missing')
    _need(type(data) is bytes, 'malformed', 'exact_json_bytes_required')
    _need(len(data) <= MAX_BYTES, 'unsupported', 'json_byte_limit')
    try:
        value = json.loads(data.decode('utf-8'), object_pairs_hook=_pairs,
                           parse_int=_parse_int, parse_float=_float,
                           parse_constant=_constant)
    except (ValueError, UnicodeError):
        raise _Fault('malformed', 'invalid_json') from None
    except RecursionError:
        raise _Fault('unsupported', 'json_depth_limit') from None
    stack, count = [(value, 0)], 0
    while stack:
        node, depth = stack.pop()
        count += 1
        _need(depth <= 12 and count <= 20000, 'unsupported', 'json_tree_limit')
        if type(node) in (dict, list):
            _need(len(node) <= 256, 'unsupported', 'json_container_limit')
            if type(node) is dict:
                _need(all(1 <= len(k) <= 64 for k in node),
                      'unsupported', 'json_key_limit')
                children = node.values()
            else:
                children = node
            stack.extend((child, depth + 1) for child in children)
        elif type(node) is str:
            _need(len(node) <= 128, 'unsupported', 'json_string_limit')
    return value


def _schema(value):
    _need(type(value) is int, 'malformed', 'schema_integer_required')
    _need(value == 1, 'unsupported', 'schema_version')


def _review(policy):
    _keys(policy, ('schema', 'operations', 'domains', 'conservation'))
    _schema(policy['schema'])
    operations = policy['operations']
    _need(type(operations) is list and 1 <= len(operations) <= 64,
          'malformed', 'invalid_operations')
    _need(all(_name(x) for x in operations), 'malformed', 'invalid_operation_name')
    _need(len(set(operations)) == len(operations), 'malformed', 'duplicate_operation')
    rows = policy['domains']
    _need(type(rows) is list and 1 <= len(rows) <= 64,
          'malformed', 'invalid_domains')
    domains = {}
    for row in rows:
        _keys(row, ('path', 'unit', 'min', 'max'))
        path = _path(row['path'])
        _need(path not in domains, 'malformed', 'duplicate_domain_path')
        _need(_name(row['unit']) and _integer(row['min']) and
              _integer(row['max']) and row['min'] <= row['max'],
              'malformed', 'invalid_domain')
        domains[path] = row
    paths = sorted(domains)
    _need(not any(b[:len(a)] == a for a, b in zip(paths, paths[1:])),
          'malformed', 'overlapping_scalar_paths')
    checks = policy['conservation']
    _need(type(checks) is list and 1 <= len(checks) <= 32,
          'malformed', 'invalid_conservation_checks')
    seen, compiled = set(), []
    for check in checks:
        _keys(check, ('id', 'unit', 'expected', 'terms'))
        _need(_name(check['id']) and check['id'] not in seen,
              'malformed', 'invalid_conservation_id')
        seen.add(check['id'])
        _need(_name(check['unit']) and _integer(check['expected']),
              'malformed', 'invalid_expected_constant')
        terms = check['terms']
        _need(type(terms) is list and 1 <= len(terms) <= 64,
              'malformed', 'invalid_linear_terms')
        used, expression = set(), []
        for term in terms:
            _keys(term, ('path', 'coefficient'))
            path, coefficient = _path(term['path']), term['coefficient']
            _need(path in domains, 'malformed', 'undefined_linear_path')
            _need(path not in used, 'malformed', 'duplicate_linear_path')
            _need(_integer(coefficient, 2**64) and coefficient != 0,
                  'malformed', 'invalid_linear_coefficient')
            _need(domains[path]['unit'] == check['unit'], 'malformed', 'mixed_units')
            used.add(path)
            expression.append((path, coefficient))
        compiled.append((check, expression))
    return set(operations), domains, compiled


def _state(state, domains):
    _need(type(state) is dict, 'malformed', 'state_object_required')
    values, stack = {}, [(state, ())]
    while stack:
        node, path = stack.pop()
        _need(len(path) <= 8, 'unsupported', 'state_depth_limit')
        if type(node) is dict:
            _need(bool(node), 'missing', 'empty_state_object')
            stack.extend((value, path + (key,)) for key, value in node.items())
        else:
            _need(_integer(node), 'malformed', 'state_integer_required')
            _need(path in domains, 'unsupported', 'unreviewed_state_path')
            values[path] = node
    _need(values.keys() == domains.keys(), 'missing', 'state_path_missing')
    return values


def verify(observations, policy, expected_sha256=None):
    """Return status, bounded diagnostics, and exact-byte evidence/policy digests."""
    result = {'status': 'missing', 'issues': [], 'evidence_sha256': None}
    try:
        reviewed = _load(policy)
        operations, domains, checks = _review(reviewed)
        result['policy_sha256'] = sha256(policy).hexdigest()
        _need(observations is not None, 'missing', 'observations_missing')
        _need(expected_sha256 is not None, 'missing', 'evidence_pin_missing')
        _need(type(expected_sha256) is str and DIGEST.fullmatch(expected_sha256),
              'malformed', 'invalid_evidence_pin')
        _need(type(observations) is bytes, 'malformed', 'exact_json_bytes_required')
        _need(len(observations) <= MAX_BYTES, 'unsupported', 'json_byte_limit')
        digest = sha256(observations).hexdigest()
        result['evidence_sha256'] = digest
        _need(digest == expected_sha256, 'malformed', 'evidence_digest_mismatch')
        document = _load(observations)
        _keys(document, ('schema', 'initial', 'steps'))
        _schema(document['schema'])
        steps = document['steps']
        _need(type(steps) is list, 'malformed', 'steps_list_required')
        _need(bool(steps), 'missing', 'transitions_missing')
        _need(len(steps) <= MAX_STEPS, 'unsupported', 'step_limit')
        snapshots = [('initial', _state(document['initial'], domains))]
        for index, step in enumerate(steps, 1):
            _keys(step, ('id', 'operation', 'committed', 'before', 'after'))
            _need(type(step['id']) is int and step['id'] == index,
                  'malformed', 'ordered_step_ids_required')
            _need(type(step['operation']) is str, 'malformed', 'operation_string_required')
            _need(step['operation'] in operations, 'unsupported', 'unreviewed_operation')
            _need(type(step['committed']) is bool, 'malformed', 'commit_boolean_required')
            for side in ('before', 'after'):
                snapshots.append((f'steps/{index}/{side}', _state(step[side], domains)))
        issues, codes, count = [], set(), 0
        def record(code, **detail):
            nonlocal count
            count += 1
            codes.add(code)
            if len(issues) < 256:
                issues.append({'code': code, **detail})
        previous = document['initial']
        for step in steps:
            if step['before'] != previous:
                record('continuity', step=step['id'])
            if not step['committed'] and step['after'] != step['before']:
                record('rollback', step=step['id'])
            previous = step['after']
        for location, values in snapshots:
            for path, domain in domains.items():
                if not domain['min'] <= values[path] <= domain['max']:
                    record('domain', location=location, path=list(path), value=values[path])
            for check, expression in checks:
                actual = sum(values[path] * coefficient for path, coefficient in expression)
                if actual != check['expected']:
                    record('conservation', location=location, check=check['id'],
                           actual=actual, expected=check['expected'], unit=check['unit'])
        result.update(status='violation' if count else 'satisfied', issues=issues,
                      violation_codes=sorted(codes), violation_count=count,
                      issues_truncated=count > len(issues), step_count=len(steps))
    except _Fault as error:
        result.update(status=error.status, issues=[{'code': error.code}])
    return result


def shrink(cases, policy, *, code):
    """Select an entire original case by (step count, byte count, case ID).

    Cases are {id: string, data: bytes, sha256: trusted digest}. Each must be
    independently replay-free evidence; this function cannot establish that fact.
    """
    try:
        _need(type(code) is str and code in CODES, 'malformed', 'invalid_failure_code')
        _need(type(cases) is list and 1 <= len(cases) <= MAX_CASES,
              'malformed', 'invalid_case_collection')
        seen, candidates = set(), []
        for case in cases:
            _keys(case, ('id', 'data', 'sha256'))
            _need(_name(case['id']) and case['id'] not in seen,
                  'malformed', 'invalid_or_duplicate_case_id')
            seen.add(case['id'])
            report = verify(case['data'], policy, case['sha256'])
            if report['status'] not in ('satisfied', 'violation'):
                return {'status': report['status'], 'case_id': case['id'],
                        'issues': report['issues']}
            if code in report['violation_codes']:
                key = (report['step_count'], len(case['data']), case['id'])
                candidates.append((key, case, report))
        _need(bool(candidates), 'missing', 'no_observed_matching_failure')
        _, selected, report = min(candidates, key=lambda item: item[0])
        return {'status': 'selected', 'case': dict(selected), 'verification': report,
                'candidates_checked': len(cases), 'method': 'minimum_observed_case'}
    except _Fault as error:
        return {'status': error.status, 'issues': [{'code': error.code}]}
