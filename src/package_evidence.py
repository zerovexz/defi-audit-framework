"""Read a sealed, admitted relation trace and check its original Forge event bytes."""
from hashlib import sha256
import json
import re

from foundation import Blocked
import package_gate
import vault


CONTAINMENT = {'egress_denied', 'host_paths_hidden', 'immutable_input', 'limits',
               'no_inherited_environment', 'scratch_writable', 'unprivileged_pid_namespace'}
TOPIC = '0x7952d9bb503af0007ca8b93cd1543ff22dc11f4a3c71933168cdef8debdbf102'


def decode_forge(tool):
    try:
        document = json.loads(tool['stdout'], object_pairs_hook=package_gate.unique_fields)
        key, = document
        tests = document[key]['test_results']
        test, = tests
        result = tests[test]
        if (key.split(':')[0].removeprefix('/package/') != tool['source']
                or test != 'test_RecordObservations()' or result['status'] != 'Success'
                or tool['test'] != test or tool['event_topic'] != TOPIC):
            raise ValueError
        logs = [row for row in result['logs'] if row['topics'][:1] == [TOPIC]]
        if not 1 <= len(logs) <= 64 or len({row['address'] for row in logs}) != 1:
            raise ValueError
        samples = []
        for index, row in enumerate(logs, 1):
            if row['topics'] != [TOPIC] or not re.fullmatch(r'0x[0-9a-f]{320}', row['data']):
                raise ValueError
            cells = [int(row['data'][start:start + 64], 16) for start in range(2, 322, 64)]
            if cells[0] != index:
                raise ValueError
            samples.append(cells)
        return samples
    except (ValueError, KeyError, TypeError, AttributeError):
        raise Blocked('package_raw_trace_mismatch') from None


def trace(root, report, project, source, manifest_pin, evidence_pin):
    artifact = report['artifact']
    if (report['status'] != 'completed' or report['artifact_verified'] is not True
            or report['evidence_hash'] != evidence_pin or artifact['id'] != report['id']
            or artifact['status'] != 'completed'
            or sha256(json.dumps(artifact, sort_keys=True).encode()).hexdigest() != evidence_pin):
        raise Blocked('package_artifact_mismatch')
    expected = package_gate.make_scope(root, project, source, manifest_pin)
    if json.dumps(report['scope'], sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise Blocked('package_scope_mismatch')
    if artifact['input_sha256'] != vault.input_digest(root, 'vault-package', expected):
        raise Blocked('package_input_digest_mismatch')
    observation = artifact['observation']
    containment = observation['containment']
    if (observation['status'] != 'completed' or observation['manifest_sha256'] != manifest_pin
            or observation['review_profile'] != 'recorded_relations' or type(containment) is not dict
            or containment.keys() != CONTAINMENT or not all(value is True for value in containment.values())):
        raise Blocked('package_containment_unverified')
    tools = observation['tools']
    required = ['solc-package', 'pashov-package', 'forge-package']
    if expected.get('source_policy'):
        required.append('semgrep')
    if expected.get('scan'):
        required.append('slither')
    if ([row['tool'] for row in tools] != required or any(row['status'] != 'completed' for row in tools)
            or any(type(row.get('exit_code')) is not int or row['exit_code'] != 0
                   for row in tools if row['tool'] != 'pashov-package')):
        raise Blocked('package_execution_incomplete')
    forge = tools[2]
    if forge['source'] not in expected['approved_inputs']:
        raise Blocked('package_recorder_mismatch')
    samples = decode_forge(forge)
    if (samples != forge['observations'] or len(samples) != len(expected['specification']['checks'])
            or any(type(n) is not int for row in forge['observations'] for n in row)):
        raise Blocked('package_raw_trace_mismatch')
    return {'samples': samples, 'tools': tools, 'specification': expected['specification'],
            'input_sha256': artifact['input_sha256']}
