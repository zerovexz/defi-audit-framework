"""Evidence-sensitive v2 register; historical publications are never rewritten.

Optional condition_applicability entries in coverage are reviewed policy inputs,
not execution evidence. Each entry binds a condition digest, adapter, environment,
adapter language and exact admitted integration profile.

Optional artifact approvals live at REVIEW_PATH. This file is a local-lead trust
boundary, not an execution receipt or a cryptographically authenticated authority.
Its schema is {schema: 2, authority: 'local_lead', decision: 'approved', reviewer:
nonempty string, obligations: {id: {obligation_sha256: digest, artifacts:
[{path: relative_path, sha256: digest}]}}}. Artifacts are JSON evidence envelopes.
The lead must control this approval file and the workspace. Coverage dictionaries
cannot approve themselves. Reading and hashing artifacts never reexecutes them.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re

from foundation import Blocked, bounded_read, local_path
import engine_results

STAGES = {
    0: 'unsupported', 1: 'documented_only', 2: 'relevant_tool_available',
    3: 'bounded_mathematical_or_model', 4: 'bounded_implementation',
    5: 'independently_graded_implementation',
}
METHODS = {
    1: ['forge', 'slither'], 2: ['forge', 'echidna', 'medusa'],
    3: ['solc', 'forge', 'geth-evm', 'evmone'],
    4: ['upgrades-core', 'forge'], 5: ['fraction', 'z3', 'cvc5', 'hypothesis'],
    6: ['forge'], 7: ['forge'], 8: ['tlc', 'quint', 'simpy'],
    9: ['forge', 'fraction'], 10: ['forge', 'fraction', 'scipy'],
    11: ['forge', 'fraction'], 12: ['fraction', 'scipy', 'salib', 'forge'],
    13: ['forge', 'fraction'], 14: ['forge', 'tlc'],
    15: ['tlc', 'alloy', 'forge'], 16: ['circom', 'circom-proof', 'gnark'],
    17: ['rust', 'go', 'clippy', 'litesvm'], 18: [], 19: [], 20: [],
}
EVIDENCE_KINDS = (
    'compiler_metadata', 'static_policy', 'sampled_model',
    'bounded_exhaustive_model', 'deductive_result', 'runtime_observation',
    'cryptographic_verification',
)
MODEL_KINDS = {'sampled_model', 'bounded_exhaustive_model', 'deductive_result'}
INDEPENDENCE_FIELDS = (
    'specification', 'implementation', 'solver', 'recorder',
    'cryptographic_library', 'grader',
)
QUANTITY_FIELDS = (
    'quantity_dimensions', 'denomination', 'integer_width', 'signedness',
    'scale', 'rounding_direction', 'tolerance_value', 'tolerance_units',
    'input_domain', 'assumption_satisfiability',
)
REVIEW_PATH = 'research/advanced-program/requirement-register-review-v2.json'
PUBLICATION_PATH = 'research/advanced-program/requirement-register-v2.json'
ARTIFACT_LIMIT = 16 * 1024 * 1024

# Exact editorial exceptions, never keyword-based capability applicability.
ITEM_KINDS = {
    'Flash-loan and flash-swap capital amplification': 'enabling_technique',
    'Borrowed or flash-loan-funded voting power': 'enabling_technique',
    'Block number or block-time assumptions across chains': 'assumption',
    'Same-block collateral assumptions and temporary balance assumptions': 'assumption',
    'Permanently locked tokens or trapped native currency': 'outcome',
    'Collateral or stablecoin depeg': 'outcome',
}
TEMPORARY_CAPITAL_ITEMS = {
    'Flash-loan and flash-swap capital amplification',
    'Borrowed or flash-loan-funded voting power',
    'Same-block collateral assumptions and temporary balance assumptions',
}
TOOL_KINDS = {
    'smtchecker-z3': 'deductive_result', 'spec-assurance': 'deductive_result',
    'tlc-settlement': 'bounded_exhaustive_model',
    'alloy': 'bounded_exhaustive_model', 'fraction-models': 'sampled_model',
    'mpmath-stress': 'sampled_model', 'scipy': 'sampled_model',
    'salib': 'sampled_model', 'circom-r1cs': 'static_policy',
}


def _fail(reason):
    raise Blocked(reason)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _digest(raw):
    return sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def _same(left, right):
    return _canonical(left) == _canonical(right)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_json_key:' + key)
        result[key] = value
    return result


def _constant(value):
    raise ValueError('nonfinite_json_number:' + value)


def _json(raw):
    return json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs,
                      parse_constant=_constant)


def taxonomy(root):
    path = 'defi-security-taxonomy.md'
    raw = bounded_read(local_path(root, path), 131072)
    try:
        lines = raw.decode('utf-8').splitlines()
    except UnicodeError:
        _fail('taxonomy_not_utf8')
    references = {}
    for line in lines:
        match = re.fullmatch(r'\[([^\]]+)\]:\s+(https?://\S+)\s*', line)
        if match:
            key, url = match.groups()
            if key in references:
                _fail('taxonomy_duplicate_reference:' + key)
            references[key] = url
    sections, identities, titles = [], set(), set()
    current = None
    for number, line in enumerate(lines, 1):
        if re.match(r'^ {0,3}#{1,6}(?:\s|$)', line):
            current = None
            match = re.fullmatch(r'### (\d+)\. (\S.*)', line)
            if match:
                area, title = int(match[1]), match[2].strip()
                if area not in range(1, 21):
                    _fail('taxonomy_family_out_of_range:' + str(area))
                if area in identities or title.casefold() in titles:
                    _fail('taxonomy_duplicate_family:' + str(area))
                identities.add(area)
                titles.add(title.casefold())
                current = dict(area=area, title=title, review_question=None,
                               items=[], references=[], line=number)
                sections.append(current)
            continue
        if current is None:
            continue
        if line.startswith('**Review question.** '):
            if current['review_question'] is not None:
                _fail('taxonomy_duplicate_review_question:' + str(current['area']))
            question = line[len('**Review question.** '):].strip()
            if not question:
                _fail('taxonomy_empty_review_question:' + str(current['area']))
            current['review_question'] = question
        elif line.startswith('- '):
            if not line[2:].strip():
                _fail('taxonomy_empty_item:' + str(number))
            current['items'].append({'text': line[2:], 'line': number})
        elif line.startswith('References.'):
            if current.get('_references_seen'):
                _fail('taxonomy_duplicate_family_references:' + str(current['area']))
            current['_references_seen'] = True
            for key in re.findall(r'\]\[([^\]]+)\]', line):
                if key not in references:
                    _fail('taxonomy_unresolved_reference:' + key)
                if references[key] not in current['references']:
                    current['references'].append(references[key])
    if identities != set(range(1, 21)):
        _fail('taxonomy_sections_incomplete')
    for section in sections:
        if not section['review_question']:
            _fail('taxonomy_missing_review_question:' + str(section['area']))
        section.pop('_references_seen', None)
    return sections, {'path': path, 'sha256': _digest(raw)}


def _unconfirmed(fields):
    return {name: {'status': 'unconfirmed', 'value': None,
                   'reason': 'No trusted structured declaration supplied.'}
            for name in fields}


def _quantities(value):
    if not isinstance(value, dict) or set(value) != set(QUANTITY_FIELDS):
        _fail('quantitative_requirements_incomplete')
    for name, field in value.items():
        if not isinstance(field, dict):
            _fail('invalid_quantity_field:' + name)
        status = field.get('status')
        if status == 'not_applicable':
            if name in {'input_domain', 'assumption_satisfiability'} or not _text(field.get('reason')):
                _fail('quantity_not_applicable_without_basis:' + name)
            continue
        if status != 'confirmed' or not _text(field.get('basis')):
            _fail('quantity_unconfirmed:' + name)
        number = field.get('value')
        valid = {
            'quantity_dimensions': isinstance(number, dict) and bool(number),
            'denomination': _text(number),
            'integer_width': type(number) is int and number > 0,
            'signedness': number in ('unsigned', 'signed', 'mathematical_integer'),
            'scale': type(number) is int and number > 0,
            'rounding_direction': number in ('floor', 'ceil', 'toward_zero', 'nearest', 'exact'),
            'tolerance_value': type(number) is int and number >= 0,
            'tolerance_units': _text(number),
            'input_domain': isinstance(number, dict) and bool(number),
            'assumption_satisfiability': number == 'nonempty',
        }[name]
        if not valid:
            _fail('invalid_quantity_value:' + name)
    return deepcopy(value)


def _independence(value):
    result = _unconfirmed(INDEPENDENCE_FIELDS)
    if value is None:
        return result
    if not isinstance(value, dict) or set(value) - set(INDEPENDENCE_FIELDS):
        _fail('invalid_independence_fields')
    for name, field in value.items():
        if not isinstance(field, dict) or field.get('status') not in {
            'independent', 'shared', 'unconfirmed', 'not_applicable'
        }:
            _fail('invalid_independence_status:' + name)
        if field['status'] != 'unconfirmed' and not _text(field.get('basis')):
            _fail('independence_basis_missing:' + name)
        result[name] = deepcopy(field)
    return result


def _methods(names, policies, available, condition_sha256):
    if not isinstance(policies, list):
        _fail('condition_applicability_must_be_list')
    proposed = list(dict.fromkeys(names + [p.get('method') for p in policies
                                        if isinstance(p, dict) and _text(p.get('method'))]))
    assessments, integrated, unavailable = [], [], []
    for name in proposed:
        if not _text(name):
            _fail('invalid_method_name')
        info = available.get(name)
        candidates = [p for p in policies if isinstance(p, dict) and p.get('method') == name]
        relevant = None
        reasons = []
        if info is None:
            reasons.append('Unknown method name; no adapter description exists.')
        for policy in candidates:
            valid = (
                info is not None and policy.get('review_status') == 'approved'
                and _text(policy.get('reviewer'))
                and policy.get('condition_sha256') == condition_sha256
                and policy.get('adapter') == name
                and _text(policy.get('environment'))
                and policy.get('adapter_language') == info.get('language')
                and _text(policy.get('relevance'))
                and isinstance(policy.get('admitted_profile'), dict)
                and bool(policy['admitted_profile'])
                and _same(policy['admitted_profile'], info.get('integration_profile'))
            )
            if valid:
                relevant = policy
                break
        if relevant is None:
            reasons.append('No complete reviewed applicability binding for this exact condition and profile.')
        adapter = 'unconfirmed' if info is None else info.get('adapter', 'unconfirmed')
        if adapter != 'implemented':
            reasons.append('Relevant adapter implementation is not declared present.')
        asset_status = 'unmeasured' if info is None else info.get('status', 'unmeasured')
        if asset_status != 'available':
            reasons.append('Required assets are missing or unmeasured.')
        assessment = {
            'method': name,
            'asset_presence': asset_status,
            'availability_basis': info.get('availability_basis', 'unspecified') if info else 'unknown_method',
            'adapter_presence': adapter,
            'execution_readiness': info.get('execution_readiness', 'unconfirmed') if info else 'unconfirmed',
            'applicability': 'reviewed_relevant' if relevant else 'unconfirmed',
            'environment': relevant['environment'] if relevant else None,
            'admitted_profile': deepcopy(relevant['admitted_profile']) if relevant else None,
            'capability': info.get('capability') if info else None,
            'limitation': info.get('limitation') if info else 'Unknown method; support is not established.',
            'reasons': reasons,
        }
        assessments.append(assessment)
        if not reasons:
            integrated.append(deepcopy(assessment))
        else:
            unavailable.append({'method': name, 'reasons': list(reasons)})
    return proposed, assessments, integrated, unavailable


def _historical_stage(item):
    explicit = item.get('historical_claimed_stage')
    if type(explicit) is int and explicit in STAGES:
        return explicit, 'reported_historical_claim'
    if item.get('operational_evidence') != 'verified':
        return 0, 'derived_from_legacy_summary_rule_not_validated'
    implementation = item.get('implementation')
    stage = (5 if implementation and item.get('benchmark_checks') else
             4 if implementation else
             3 if item.get('abstract_model') or item.get('other_evidence') else 0)
    return stage, 'derived_from_legacy_summary_rule_not_validated'


def _claims(item):
    claims = []
    for field in ('implementation', 'abstract_model', 'other_evidence', 'benchmark_checks'):
        value = item.get(field)
        if value is None or value == {}:
            continue
        kind, basis = None, 'inferred_from_summary_role_not_validated'
        if isinstance(value, dict):
            if value.get('evidence_kind') in EVIDENCE_KINDS:
                kind, basis = value['evidence_kind'], 'reported_not_validated'
            elif value.get('tool') in TOOL_KINDS:
                kind = TOOL_KINDS[value['tool']]
            elif value.get('support') == 'compiler':
                kind = 'compiler_metadata'
            elif value.get('support') == 'proof':
                kind = 'cryptographic_verification'
        if kind is None:
            if field == 'implementation':
                kind = 'runtime_observation'
            elif field == 'abstract_model':
                kind = 'sampled_model'
        claims.append({'summary_field': field, 'evidence_kind': kind,
                       'classification_basis': basis, 'validation_status': 'unconfirmed',
                       'summary': deepcopy(value)})
    return claims


def _artifact(root, reference, as_json=False):
    if not isinstance(reference, dict):
        _fail('artifact_reference_missing')
    name, digest = reference.get('path'), reference.get('sha256')
    if (not _text(name) or '\\' in name or ':' in name
            or PurePosixPath(name).is_absolute()
            or any(part in ('', '.', '..') for part in name.split('/'))
            or not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest)):
        _fail('invalid_artifact_reference')
    path = local_path(root, name)
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
    except ValueError:
        _fail('artifact_outside_workspace')
    raw = bounded_read(path, ARTIFACT_LIMIT)
    if not raw or _digest(raw) != digest:
        _fail('artifact_digest_mismatch:' + name)
    if not as_json:
        return raw
    result = _json(raw)
    if not isinstance(result, dict):
        _fail('artifact_json_object_required:' + name)
    return result


def _load_reviews(root):
    path = local_path(root, REVIEW_PATH)
    if not path.is_file():
        return {}, ['No separate local-lead artifact approval manifest supplied.']
    try:
        data = _json(bounded_read(path, ARTIFACT_LIMIT))
        if (not isinstance(data, dict) or data.get('schema') != 2
                or data.get('authority') != 'local_lead'
                or data.get('decision') != 'approved'
                or not _text(data.get('reviewer'))
                or not isinstance(data.get('obligations'), dict)):
            _fail('invalid_review_manifest')
        return data['obligations'], []
    except (Blocked, OSError, ValueError, TypeError) as error:
        return {}, ['Review manifest rejected: ' + str(error)]


def _bound_json(root, bindings, name, obligation):
    data = _artifact(root, bindings.get(name), True)
    if data.get('obligation_sha256') != obligation:
        _fail('artifact_obligation_mismatch:' + name)
    return data


def _runtime(root, bindings, obligation):
    source = bindings.get('source')
    _artifact(root, source)
    build = _bound_json(root, bindings, 'build', obligation)
    if build.get('source_sha256') != source['sha256']:
        _fail('build_source_mismatch')
    _artifact(root, build.get('binary'))
    runtime = _bound_json(root, bindings, 'runtime', obligation)
    for field in ('identity', 'version', 'environment', 'admitted_profile'):
        if not _text(runtime.get(field)):
            _fail('runtime_binding_missing:' + field)
    recorder = _bound_json(root, bindings, 'recorder', obligation)
    if not _text(recorder.get('identity')):
        _fail('recorder_identity_missing')
    _artifact(root, recorder.get('source'))
    if recorder.get('runtime_sha256') != bindings['runtime']['sha256']:
        _fail('recorder_runtime_mismatch')
    observations = _bound_json(root, bindings, 'observations', obligation)
    for name in ('source', 'build', 'runtime', 'recorder'):
        if observations.get(name + '_sha256') != bindings[name]['sha256']:
            _fail('observation_binding_mismatch:' + name)
    cases = {}
    for key, status in (('accepted', 'accepted'), ('rejected', 'rejected')):
        entries = observations.get(key)
        if not isinstance(entries, list) or not entries:
            _fail('measured_' + key + '_path_missing')
        for entry in entries:
            if (not isinstance(entry, dict) or not _text(entry.get('case'))
                    or entry['case'] in cases or entry.get('status') != status
                    or not isinstance(entry.get('pre_state'), dict) or not entry['pre_state']
                    or not isinstance(entry.get('post_state'), dict) or not entry['post_state']):
                _fail('invalid_measured_state')
            if status == 'rejected' and not _same(entry['pre_state'], entry['post_state']):
                _fail('rejection_did_not_preserve_recorded_state')
            cases[entry['case']] = entry
    return cases


def _grade(root, bindings, obligation, cases, independence):
    _artifact(root, bindings.get('specification'))
    expected = _bound_json(root, bindings, 'expected', obligation)
    if (expected.get('origin') != 'independent_specification'
            or not _text(expected.get('author'))
            or expected.get('specification_sha256') != bindings['specification']['sha256']):
        _fail('independent_expected_provenance_missing')
    for name in ('specification', 'grader'):
        if independence[name]['status'] != 'independent':
            _fail('independence_unconfirmed:' + name)
    rows = expected.get('results')
    if not isinstance(rows, list) or len(rows) != len(cases):
        _fail('expected_case_set_mismatch')
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or row.get('case') not in cases or row['case'] in seen:
            _fail('expected_case_set_mismatch')
        seen.add(row['case'])
        measured = cases[row['case']]
        if row.get('status') != measured['status'] or not _same(row.get('post_state'), measured['post_state']):
            _fail('expected_result_disagrees')
    grader = _bound_json(root, bindings, 'grader', obligation)
    if not _text(grader.get('identity')) or not _text(grader.get('author')):
        _fail('grader_provenance_missing')
    _artifact(root, grader.get('source'))
    for name in ('expected', 'observations', 'specification'):
        if grader.get(name + '_sha256') != bindings[name]['sha256']:
            _fail('grader_binding_mismatch:' + name)
    if grader.get('status') != 'completed' or grader.get('passed') is not True:
        _fail('grader_not_passed')
    controls = _bound_json(root, bindings, 'controls', obligation)
    for name in ('expected', 'observations', 'grader'):
        if controls.get(name + '_sha256') != bindings[name]['sha256']:
            _fail('control_binding_mismatch:' + name)
    entries = controls.get('cases')
    if not isinstance(entries, list):
        _fail('labeled_controls_missing')
    labels = set()
    for control in entries:
        if not isinstance(control, dict):
            _fail('invalid_control')
        label = control.get('label')
        status = {'positive': 'accepted', 'opposed': 'rejected'}.get(label)
        case = cases.get(control.get('case'))
        if (status is None or case is None or not _text(control.get('rationale'))
                or control.get('expected_status') != status
                or control.get('observed_status') != status or case['status'] != status):
            _fail('invalid_control')
        labels.add(label)
    if labels != {'positive', 'opposed'}:
        _fail('positive_opposed_controls_missing')


def _validate_envelope(root, reference, row):
    envelope = _artifact(root, reference, True)
    obligation = row['obligation_sha256']
    if (envelope.get('schema') != 2 or envelope.get('obligation_id') != row['id']
            or envelope.get('obligation_sha256') != obligation):
        _fail('evidence_envelope_obligation_mismatch')
    if envelope.get('verdict') != 'verified':
        _fail('nonverified_or_contradictory_review_evidence')
    kind = envelope.get('evidence_kind')
    if kind not in EVIDENCE_KINDS:
        _fail('unknown_evidence_kind')
    bindings = envelope.get('bindings')
    if not isinstance(bindings, dict):
        _fail('evidence_bindings_missing')
    quantities = _quantities(envelope.get('quantitative_requirements'))
    independence = _independence(envelope.get('independence'))
    missing = []
    if kind == 'runtime_observation':
        cases = _runtime(root, bindings, obligation)
        stage = 4
        try:
            _grade(root, bindings, obligation, cases, independence)
            stage = 5
        except (Blocked, OSError, ValueError, TypeError, KeyError) as error:
            missing.append('Stage 5 unconfirmed: ' + str(error))
    elif kind in MODEL_KINDS:
        _artifact(root, bindings.get('specification'))
        _artifact(root, bindings.get('model'))
        result = _bound_json(root, bindings, 'result', obligation)
        if (result.get('verdict') != 'verified'
                or result.get('model_sha256') != bindings['model']['sha256']
                or result.get('specification_sha256') != bindings['specification']['sha256']
                or result.get('assumption_domain') != 'nonempty'
                or not isinstance(result.get('domain'), dict) or not result['domain']):
            _fail('model_result_binding_or_domain_missing')
        if kind == 'sampled_model' and not (
                isinstance(result.get('samples'), list) and result['samples']):
            _fail('model_samples_missing')
        if kind == 'bounded_exhaustive_model' and not (
                result.get('exhaustive') is True and _text(result.get('finite_bound'))):
            _fail('finite_exhaustive_scope_missing')
        if kind == 'deductive_result' and not (
                result.get('solver_outcome') == 'proven' and _text(result.get('logic'))):
            _fail('deductive_result_incomplete')
        stage = 3
    else:
        # These kinds do not acquire mathematical or implementation status merely
        # because a compiler, policy checker or proof verifier reported success.
        required = ['source', 'result']
        if kind == 'cryptographic_verification':
            required += ['proof', 'verification_key', 'public_inputs']
        for name in required:
            _artifact(root, bindings.get(name))
        result = _bound_json(root, bindings, 'result', obligation)
        if result.get('verdict') != 'verified':
            _fail('nonordinal_result_not_verified')
        stage = 1
    return {
        'stage': stage, 'evidence_kind': kind, 'envelope': deepcopy(reference),
        'bindings': deepcopy(bindings), 'quantitative_requirements': quantities,
        'independence': independence, 'missing': missing,
        'validation_basis': 'local_lead_approval_and_checked_digest_bindings_not_reexecution',
    }


def _review(root, row, reviews, manifest_missing):
    entry = reviews.get(row['id'])
    valid, missing = [], list(manifest_missing)
    if entry is None:
        missing.append('No trusted artifact approval for this exact obligation.')
    elif (not isinstance(entry, dict)
          or entry.get('obligation_sha256') != row['obligation_sha256']
          or not isinstance(entry.get('artifacts'), list) or not entry['artifacts']):
        missing.append('Artifact approval is incomplete or bound to another obligation.')
    else:
        rejected = False
        for reference in entry['artifacts']:
            try:
                valid.append(_validate_envelope(root, reference, row))
            except (Blocked, OSError, ValueError, TypeError, KeyError) as error:
                missing.append('Artifact review rejected: ' + str(error))
                rejected = True
        # Do not silently select favorable evidence while ignoring a contradictory,
        # malformed or stale approved envelope. The lead must adjudicate it first.
        if rejected:
            valid = []
    for evidence in valid:
        missing.extend(evidence['missing'])
    best = max(valid, key=lambda evidence: evidence['stage']) if valid else None
    row['validated_evidence'] = valid
    row['review_validated_stage'] = best['stage'] if best else None
    row['review_validation_status'] = 'artifact_bound' if best else 'unconfirmed'
    row['review_missing'] = missing
    row['stage'] = best['stage'] if best else (0 if row['historical_claimed_stage'] == 0 else 1)
    row['stage_basis'] = ('typed_artifact_bound_review' if best else
                          'historical_promotion_unconfirmed_documentation_only')
    row['stage4_confirmation'] = 'confirmed' if best and best['stage'] >= 4 else 'unconfirmed'
    row['stage5_confirmation'] = 'confirmed' if best and best['stage'] == 5 else 'unconfirmed'
    if best:
        row['quantitative_requirements'] = best['quantitative_requirements']
        row['independence'] = best['independence']
    row['abstract_model_support'] = [v for v in valid if v['evidence_kind'] in MODEL_KINDS]
    row['implementation_evidence'] = [v for v in valid if v['stage'] >= 4]
    row['independently_graded_evidence'] = [v for v in valid if v['stage'] == 5]
    row['other_evidence'] = [v for v in valid if v['evidence_kind'] not in MODEL_KINDS | {'runtime_observation'}]


def _obligation_digest(row):
    fields = ('id', 'kind', 'scope', 'security_guarantee', 'failure_condition',
              'assumptions', 'limitations', 'protocol_families')
    return _digest(_canonical({key: row[key] for key in fields}))


def _common(row):
    row.update(quantitative_requirements=_unconfirmed(QUANTITY_FIELDS),
               independence=_unconfirmed(INDEPENDENCE_FIELDS),
               abstract_model_support=[], implementation_evidence=[],
               independently_graded_evidence=[], other_evidence=[],
               validated_evidence=[])
    row['condition_sha256'] = _digest(row['failure_condition'].encode('utf-8'))
    row['obligation_sha256'] = _obligation_digest(row)
    return row


def build(root, coverage):
    sections, source = taxonomy(root)
    available = engine_results.describe(root)
    policies = coverage.get('condition_applicability', {})
    if not isinstance(policies, dict):
        _fail('condition_applicability_must_be_mapping')
    reviews, manifest_missing = _load_reviews(root)
    rows, seen = [], set()
    for section in sections:
        area = section['area']
        for index, item in enumerate(section['items'], 1):
            identity = f'SCOPE-{area:02}-{index:02}'
            kind = ITEM_KINDS.get(item['text'], 'weakness')
            row = _common({
                'id': identity, 'kind': 'wider_defensive_requirement', 'area': area,
                'scope': 'local_protocol_verification' if area <= 17 else 'outside_current_execution_scope',
                'taxonomy_item_kind': kind,
                'taxonomy_item_kind_basis': 'exact_editorial_exception' if item['text'] in ITEM_KINDS else 'reviewable_taxonomy_inventory_default',
                'security_guarantee': section['review_question'],
                'failure_condition': item['text'], 'protocol_families': [section['title']],
                'assumptions': ['Select the exact policy, units, environment and threat model before execution.'],
                'limitations': ['A related bounded fixture cannot establish support for this complete condition.'],
                'unsupported_functionality': ['No generic implementation assurance is established for this complete condition.'],
                'invariants_requested': (['authority', 'solvency', 'accounting']
                                         if item['text'] in TEMPORARY_CAPITAL_ITEMS else []),
                'invariant_specification_status': 'unconfirmed',
                'sources': [dict(source, line=item['line']), *(
                    {'url': url, 'kind': 'taxonomy_reference_not_reverified_here'}
                    for url in section['references'])],
            })
            proposed, assessments, integrated, unavailable_methods = _methods(
                list(METHODS[area]), policies.get(identity, []), available, row['condition_sha256'])
            stage = 2 if integrated else 1
            row.update(proposed_methods=proposed, method_assessments=assessments,
                       integrated_methods=integrated, unavailable_methods=unavailable_methods,
                       verification_approaches=proposed, actual_integrated_capabilities=integrated,
                       implementation_environments=sorted({v['environment'] for v in integrated}),
                       stage=stage, historical_claimed_stage=None,
                       review_validated_stage=stage, review_validation_status='policy_only_no_execution',
                       stage_basis='reviewed_condition_applicability' if integrated else 'taxonomy_documentation_only',
                       stage4_confirmation='unconfirmed', stage5_confirmation='unconfirmed',
                       review_missing=['No condition-specific runtime assurance is inferred from tool presence.'])
            rows.append(row)
            seen.add(identity)
    for item in coverage.get('requirements', []):
        identity = 'LOCAL-' + item['id']
        if identity in seen:
            _fail('duplicate_local_obligation:' + identity)
        seen.add(identity)
        historical, historical_basis = _historical_stage(item)
        limitation = item.get('limitations') or 'Scope exclusions have not been supplied; unrestricted support is not established.'
        row = _common({
            'id': identity, 'kind': 'historical_local_obligation', 'area': None,
            'scope': 'bounded_original_local_catalog', 'taxonomy_item_kind': None,
            'security_guarantee': item['acceptance'], 'failure_condition': item['requirement'],
            'protocol_families': [item.get('module')], 'implementation_environments': [],
            'assumptions': [item.get('assumptions', 'Assumptions are unspecified.')],
            'limitations': [limitation, 'This local fixture cannot promote a wider scope requirement without its own explicit evidence.'],
            'unsupported_functionality': [limitation, 'Anything beyond the exact admitted obligation remains unsupported or unmeasured.'],
            'historical_claimed_stage': historical, 'historical_stage_basis': historical_basis,
            'historical_operational_evidence': item.get('operational_evidence'),
            'historically_available_methods': deepcopy(item.get('available_methods', [])),
            'historical_evidence_claims': _claims(item),
            'sources': [{'path': 'research/advanced-program/current-coverage.json',
                         'local_id': item['id'], 'kind': 'historical_summary_not_runtime_artifact'}],
        })
        names = list(dict.fromkeys(item.get('catalog_methods', []) + item.get('available_methods', [])))
        proposed, assessments, integrated, unavailable_methods = _methods(
            names, policies.get(identity, []), available, row['condition_sha256'])
        row.update(proposed_methods=proposed, method_assessments=assessments,
                   integrated_methods=integrated, unavailable_methods=unavailable_methods,
                   verification_approaches=proposed, actual_integrated_capabilities=integrated)
        _review(root, row, reviews, manifest_missing)
        rows.append(row)
    for row in rows:
        row['stage_name'] = STAGES[row['stage']]
        row['evidence_kinds'] = sorted({
            evidence['evidence_kind']
            for evidence in row.get('historical_evidence_claims', []) + row['validated_evidence']
            if evidence.get('evidence_kind') is not None})
    unused_policies = sorted(set(policies) - seen)
    return {
        'schema': 2, 'stages': STAGES, 'evidence_kind_vocabulary': list(EVIDENCE_KINDS),
        'records': rows,
        'stage_counts': dict(sorted(Counter(row['stage_name'] for row in rows).items())),
        'review_validated_stage_counts': dict(Counter(
            str(row['review_validated_stage']) if row['review_validated_stage'] is not None else 'unconfirmed'
            for row in rows)),
        'wider_taxonomy_requirements': sum(row['kind'] == 'wider_defensive_requirement' for row in rows),
        'local_records_supplied': sum(row['kind'] == 'historical_local_obligation' for row in rows),
        'original_local_obligations': coverage.get('total'),
        'original_local_bounded': coverage.get('bounded_anchors'),
        'historical_denominator_status': 'reported_not_revalidated',
        'unused_condition_applicability_ids': unused_policies,
        'taxonomy_source': source,
        'artifact_trust_policy': 'Local lead controls the separate v2 approval manifest and workspace; digest checks are not reexecution or source-equivalence proofs.',
        'scope': 'Extensible scoped register, not exhaustive attack coverage. Local evidence never automatically promotes wider conditions.',
        'attack_detection_percentage': None, 'overall_security_percentage': None,
        'network': False,
    }


def published(root):
    return _json(bounded_read(local_path(root, PUBLICATION_PATH), ARTIFACT_LIMIT))
