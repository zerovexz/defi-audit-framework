"""Validate original evidence before it enters a reusable package assessment."""
from hashlib import sha256
import json

from foundation import Blocked
import package_evidence
import verification


def checked(report, package, expected_scope=None, expected_digest=None, root=None):
    artifact = report.get('artifact')
    if report.get('artifact_verified') is not True or type(artifact) is not dict:
        raise Blocked('workflow_artifact_unverified')
    digest = sha256(json.dumps(artifact, sort_keys=True).encode()).hexdigest()
    if (digest != report.get('evidence_hash') or expected_digest and digest != expected_digest
            or artifact.get('id') != report['id'] or artifact.get('status') != report['status']
            or artifact.get('input_sha256') != package['input_sha256']):
        raise Blocked('workflow_artifact_binding_mismatch')
    if expected_scope is not None and json.dumps(report.get('scope'), sort_keys=True) != json.dumps(expected_scope, sort_keys=True):
        raise Blocked('workflow_scope_binding_mismatch')
    observation = artifact.get('observation')
    if type(observation) is not dict:
        if report['status'] == 'completed':
            raise Blocked('workflow_original_observation_missing')
        return report
    containment = observation.get('containment')
    if (type(containment) is not dict or containment.keys() != package_evidence.CONTAINMENT
            or any(value is not True for value in containment.values())):
        raise Blocked('workflow_containment_unverified')
    names = [row.get('tool') for row in observation.get('tools', [])]
    if len(names) != len(set(names)):
        raise Blocked('workflow_duplicate_tool')
    if package['route'] == 'solidity':
        forge = [row for row in observation.get('tools', []) if row.get('tool') == 'forge-package']
        if len(forge) == 1 and forge[0].get('status') == 'completed':
            samples = package_evidence.decode_forge(forge[0])
            if (samples != forge[0].get('observations')
                    or any(type(cell) is not int for row in forge[0]['observations'] for cell in row)):
                raise Blocked('workflow_raw_measurements_mismatch')
    if package['route'] in ('vyper', 'native-go', 'native-rust'):
        if root is None:
            raise Blocked('runtime_raw_evidence_required')
        import workflow_model_evidence
        workflow_model_evidence.check(report, package['route'], root)
    if package['route'] in ('solana-system', 'circuit-proof'):
        if root is None:
            raise Blocked('qualified_runtime_grader_required')
        if package['route'] == 'solana-system':
            if report['status'] == 'completed':
                import litesvm_evidence
                litesvm_evidence.grade(root, report, report['id'], digest, project=package['project'])
        else:
            import circom_proof_evidence
            circom_proof_evidence.grade(root, report, report['id'], digest)
    return report


def conclusion(analysis, packages, unassessed):
    checks = analysis['checks']
    assessments = [row for row in checks if row['purpose'] == 'assessment']
    violations = [row['id'] for row in assessments if row['status'] == 'violated']
    unresolved = [row['id'] for row in assessments if row['status'] in ('incomplete', 'unsupported')]
    not_applicable = [row['id'] for row in assessments if row['status'] == 'not_applicable']
    if violations:
        status = 'violations_found'
    elif unresolved or unassessed or not assessments or any(row.get('evidence_error') for row in packages.values()):
        status = 'incomplete'
    elif not any(row['status'] == 'satisfied' for row in assessments):
        status = 'not_applicable'
    else:
        status = 'reviewed_checks_satisfied'
    checked_scope = ('violated' if violations else 'incomplete' if unresolved or not assessments
                     else 'not_applicable' if not any(row['status'] == 'satisfied' for row in assessments) else 'satisfied')
    return {'status': status, 'checked_scope_status': checked_scope,
            'violations': violations, 'unresolved_checks': unresolved,
            'not_applicable_checks': not_applicable,
            'satisfied_checks': [row['id'] for row in assessments if row['status'] == 'satisfied'],
            'unassessed': unassessed, 'production_assurance': 'not_established',
            'meaning': 'Conclusions apply only to the reviewed checks, original measurements and declared assumptions.'}


def render(result):
    lines = [result['description'], 'Conclusion: ' + result['conclusion']['status'],
             'Assessment: ' + result['id'], '']
    for alias, package in result['packages'].items():
        lines.append(f"{alias}: {package['status']} (job {package['job']})")
        if package.get('evidence_error'):
            lines.append('  Evidence error: ' + package['evidence_error'])
        for tool in package.get('tools', []):
            lines.append(f"  {tool['tool']}: {tool['status']}")
    lines.append('')
    for row in result['analysis']['checks']:
        text = f"{row['id']}: {row['status']} [{row.get('evidence_kind', 'implementation')}]"
        if 'left' in row:
            text += f"; measured {row['left']} {row['comparison']} reviewed {row['right']} {row['unit']}"
        if row.get('reason'):
            text += '; ' + row['reason']
        lines.append(text)
        lines.append('  Assumptions: ' + row['assumptions'])
        lines.append('  Limit: ' + row['limit'])
    if result['conclusion']['unassessed']:
        lines.extend(['', 'Unassessed requirements:'])
        lines.extend('  ' + item for item in result['conclusion']['unassessed'])
    lines.extend(['', 'Static observations require adjudication; runtime samples, mathematical references, model proofs and AI opinions retain separate scopes.',
                  'Production assurance is not established.'])
    return '\n'.join(lines)
