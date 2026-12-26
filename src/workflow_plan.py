"""Bind explicit local package approvals to independent, reviewed assertion plans."""
from hashlib import sha256
import json
import re

from foundation import Blocked, bounded_read, local_path
import assessment_plan
import package_compatibility
import package_gate
import verification
import vault
import workflow_runtime


PATH = re.compile(r'specifications/workflows/[a-z][a-z0-9-]{0,47}\.json')


def read(root, path, pin):
    if not verification.matches(PATH, path) or not verification.matches(verification.DIGEST, pin):
        raise Blocked('invalid_workflow_pin')
    raw = bounded_read(local_path(root, path), 65536)
    if sha256(raw).hexdigest() != pin:
        raise Blocked('workflow_digest_mismatch')
    document = json.loads(raw, object_pairs_hook=package_gate.unique_fields)
    verification.fields(document, ('schema', 'description', 'assertions', 'packages', 'unassessed'))
    if (type(document['schema']) is not int or document['schema'] != 1
            or not verification.description(document['description'])
            or type(document['packages']) is not dict or not 1 <= len(document['packages']) <= 12
            or type(document['unassessed']) is not list or len(document['unassessed']) > 32
            or any(not verification.description(value) for value in document['unassessed'])):
        raise Blocked('invalid_workflow')
    verification.fields(document['assertions'], ('path', 'sha256'))
    assertions = verification.read_plan(root, document['assertions']['path'], document['assertions']['sha256'])
    if assertions['schema'] != 2 or document['packages'].keys() != assertions['packages'].keys():
        raise Blocked('workflow_assertion_packages_mismatch')
    packages = {}
    for alias, binding in document['packages'].items():
        if not verification.matches(verification.NAME, alias):
            raise Blocked('invalid_workflow_alias')
        if type(binding) is not dict:
            raise Blocked('invalid_workflow_package_binding')
        if binding.get('mode') == 'execute':
            package = assertions['packages'][alias]
            if package['route'] != 'solidity':
                packages[alias] = workflow_runtime.prepare(root, package, binding)
                continue
            verification.fields(binding, ('mode', 'source', 'manifest_sha256'))
            if binding['manifest_sha256'] != package['manifest_sha256']:
                raise Blocked('workflow_execution_route_mismatch')
            scope = package_gate.make_scope(root, package['project'], binding['source'], binding['manifest_sha256'])
            digest = vault.input_digest(root, 'vault-package', scope)
            if digest != package['input_sha256']:
                raise Blocked('workflow_input_pin_mismatch')
            compatibility = package_compatibility.inspect(root, scope)
            steps = assessment_plan.engine_steps(root, scope)
            ready = compatibility['status'] == 'ready' and all(row['status'] == 'selected' for row in steps if row['role'] == 'required')
            packages[alias] = {'mode': 'execute', 'scope': scope, 'input_sha256': digest,
                               'compatibility': compatibility, 'engines': steps,
                               'status': 'ready' if ready else 'unsupported'}
        elif binding.get('mode') == 'evidence':
            verification.fields(binding, ('mode', 'job', 'evidence_sha256'))
            if (not verification.matches(verification.JOB, binding['job'])
                    or not verification.matches(verification.DIGEST, binding['evidence_sha256'])):
                raise Blocked('invalid_workflow_evidence_binding')
            packages[alias] = dict(binding, status='requires_verified_evidence')
        else:
            raise Blocked('unsupported_workflow_mode')
    return {'document': document, 'assertions': assertions, 'packages': packages, 'path': path, 'sha256': pin}


def preview(plan):
    result = {'schema': 1, 'status': 'ready' if all(row['status'] != 'unsupported' for row in plan['packages'].values()) else 'unsupported',
            'workflow_sha256': plan['sha256'], 'description': plan['document']['description'],
            'assertion_plan': plan['document']['assertions'], 'unassessed': plan['document']['unassessed'],
            'packages': {alias: {key: value for key, value in row.items() if key != 'scope'} for alias, row in plan['packages'].items()},
            'checks': [{'id': check['id'], 'package': check['package'], 'requirement': check['requirement'],
                        'assumptions': check['assumptions'], 'limit': check['limit'], 'purpose': check['purpose']}
                       for check in plan['assertions']['checks']],
            'execution': 'requires --execute-approved; preview starts no jobs and calls no providers'}
    conversions = []
    def collect(node, alias, identifier):
        if type(node) is not dict:
            return
        if node.get('op') == 'convert':
            conversions.append({'package': alias, 'check': identifier,
                                **{key: value for key, value in node.items() if key not in ('op', 'operand')}})
        for value in node.values():
            if type(value) is dict:
                collect(value, alias, identifier)
    for check in plan['assertions']['checks']:
        collect(check['assert'], check['package'], check['id'])
        collect(check['when'], check['package'], check['id'])
    if conversions:
        result['reviewed_unit_conversions'] = conversions
    return result
