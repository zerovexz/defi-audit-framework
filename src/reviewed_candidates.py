"""Revalidate the three externally reviewed bounded candidates and their original controls."""
from hashlib import sha256
import json
from types import ModuleType

from foundation import Blocked, bounded_read, local_path
import package_evidence
import verification
import workflow_evidence
import workflow_plan

INDEX = 'research/omni-resumed/candidate-decisions.json'
INDEX_SHA256 = '16bbfb6234316a44259150107badc65aae5c50c663c8d1d7b6feea969087f945'
REQUIREMENTS = {'callback-redemption-atomicity', 'stable-basket-recovery', 'withdrawal-backpressure'}


def pinned(root, binding, maximum=512 << 10):
    raw = bounded_read(local_path(root, binding['path']), maximum)
    if sha256(raw).hexdigest() != binding['sha256']:
        raise Blocked('reviewed_candidate_pin_mismatch')
    return raw


def reviewed(root, binding, requirement):
    packet_raw = pinned(root, binding['packet'])
    packet = json.loads(packet_raw)
    receipt = json.loads(pinned(root, binding['receipt']))
    response_raw = pinned(root, binding['response'])
    response = json.loads(response_raw)
    if (receipt['status'] != 'completed' or receipt['model'] != 'gpt-6.1-sol'
            or receipt['provider'] not in ('openai', 'omni2')
            or receipt['packet_sha256'] != sha256(packet_raw).hexdigest()
            or receipt['response_sha256'] != sha256(response_raw).hexdigest()
            or response.get('acceptance') != 'accept_bounded'
            or response['decisions'][requirement]['acceptance'] != 'accept_bounded'):
        raise Blocked('reviewed_candidate_review_not_accepted')
    for path, item in packet['files'].items():
        if sha256(bounded_read(local_path(root, path), 512 << 10)).hexdigest() != item['sha256']:
            raise Blocked('reviewed_candidate_source_changed')
    return {'id': binding['id'], 'response_sha256': binding['response']['sha256'],
            'kind': 'AI_source_and_financial_specification_review', 'authority': 'advisory_review_adjudicated_by_local_lead'}


def runtime(root, binding, read_job, references):
    plan = workflow_plan.read(root, binding['workflow']['path'], binding['workflow']['sha256'])
    alias = binding['alias']
    package = plan['assertions']['packages'][alias]
    report = read_job(binding['job'])
    request = plan['packages'][alias]
    workflow_evidence.checked(report, package, request.get('scope'), binding['evidence_sha256'], root)
    if report['id'] != binding['job']:
        raise Blocked('reviewed_candidate_job_mismatch')
    if report['status'] == 'completed':
        package_evidence.trace(root, report, package['project'], request['scope']['source'],
                               package['manifest_sha256'], binding['evidence_sha256'])
    evaluated = verification.evaluate(plan['assertions'], {alias: binding['job']}, lambda _: report)
    if evaluated['status_counts'] != binding['expected_counts']:
        raise Blocked('reviewed_candidate_controls_disagree')
    arithmetic = binding['reference']
    reference_checks = 0
    if arithmetic:
        source = references[arithmetic['id']]
        module = ModuleType('reviewed_candidate_reference')
        exec(compile(source, 'reviewed_candidate_reference.py', 'exec'), module.__dict__)
        expected = module.expected(*arithmetic['args'])
        state, values, _ = verification.values(report, package)
        if state != 'available' or set(values) != {key for key, _ in expected}:
            raise Blocked('reviewed_candidate_reference_measurements_missing')
        if any(values[key]['value'] != value for key, value in expected):
            raise Blocked('reviewed_candidate_reference_disagrees')
        reference_checks = len(expected)
    checks = [row['id'] for row in evaluated['checks'] if row['status'] == 'satisfied']
    return {'name': binding['name'], 'job': report['id'], 'sha256': binding['evidence_sha256'],
            'counts': evaluated['status_counts'], 'reference_values_checked': reference_checks,
            'checks': checks, 'package_manifest_sha256': package['manifest_sha256']}


def published(root, read_job):
    raw = bounded_read(local_path(root, INDEX), 32768)
    if sha256(raw).hexdigest() != INDEX_SHA256:
        raise Blocked('reviewed_candidate_index_changed')
    index = json.loads(raw)
    if set(index['closures']) != REQUIREMENTS:
        raise Blocked('reviewed_candidate_requirement_set_changed')
    references = {name: pinned(root, binding, 32768) for name, binding in index['references'].items()}
    closures = {}
    for requirement, closure in index['closures'].items():
        review = reviewed(root, closure['review'], requirement)
        results = [runtime(root, binding, read_job, references) for binding in closure['runtime']]
        accepted = [row for row in results if row['reference_values_checked']]
        primary = accepted[-1] if requirement == 'withdrawal-backpressure' else accepted[0]
        closures[requirement] = dict(primary, requirement=requirement, review=review, runs=results,
            status='verified', limitations=closure['limitations'], evidence_kind='implementation',
            mathematical_reference='independent_local_reference_reexecuted',
            formal_or_source_equivalence='not_established', index_sha256=INDEX_SHA256)
    return closures
