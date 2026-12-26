"""Reconstruct runtime quantities from raw outputs before trusting model summaries."""
from hashlib import sha256
import json
import re

from foundation import Blocked, bounded_read, local_path
import native_cases
import package_gate
import vyper_package


EVENT = '0x7952d9bb503af0007ca8b93cd1543ff22dc11f4a3c71933168cdef8debdbf102'
ABIS = {
    'Custody.vy': {('constructor', '', (), (), 'nonpayable'),
                   ('function', 'appoint', ('address',), (), 'nonpayable'),
                   ('function', 'add_funding', ('uint256',), (), 'nonpayable'),
                   ('function', 'release', ('address', 'uint256'), ('bool',), 'nonpayable'),
                   ('function', 'settler', (), ('address',), 'view'),
                   ('function', 'available', (), ('uint256',), 'view'),
                   ('function', 'paid', ('address',), ('uint256',), 'view')},
    'Settlement.vy': {('constructor', '', ('address',), (), 'nonpayable'),
                      ('function', 'queue', ('address', 'uint256'), (), 'nonpayable'),
                      ('function', 'settle', (), (), 'nonpayable'),
                      ('function', 'pending', ('address',), ('uint256',), 'view')},
}


def outcome(row, exit_code=0):
    if row['status'] != 'completed' or type(row['exit_code']) is not int or row['exit_code'] != exit_code:
        raise ValueError('runtime_output_incomplete')


def vyper(tool, scope, root):
    outcomes = tool['outcomes']
    if [row['tool'] for row in outcomes] != ['vyper-settlement-compile', 'vyper-settlement-forge']:
        raise ValueError('unexpected_vyper_outputs')
    for row in outcomes:
        outcome(row)
    compilation = json.loads(outcomes[0]['stdout'], object_pairs_hook=package_gate.unique_fields)
    if any(row.get('severity') == 'error' for row in compilation.get('errors', [])):
        raise ValueError('compiler_rejected_source')
    codes = {}
    for entry in ('Custody.vy', 'Settlement.vy'):
        contract, = compilation['contracts'][entry].values()
        signatures = [(item['type'], item.get('name', ''), tuple(arg['type'] for arg in item['inputs']),
                       tuple(arg['type'] for arg in item.get('outputs', [])), item['stateMutability'])
                      for item in contract['abi']]
        if len(signatures) != len(ABIS[entry]) or set(signatures) != ABIS[entry]:
            raise ValueError('component_abi_mismatch')
        code = contract['evm']['bytecode']['object']
        if not re.fullmatch(r'0x(?:[a-f0-9]{2}){1,8192}', code):
            raise ValueError('invalid_component_code')
        codes[entry] = sha256(bytes.fromhex(code[2:])).hexdigest()
    if codes != tool['component_bytecode_sha256'] or tool['verified_component_abis'] != sorted(codes):
        raise ValueError('component_summary_changed')
    raw, _ = vyper_package.approve(root, scope['vyper_package']['source'], scope['vyper_package']['sha256'])
    if sha256(raw).hexdigest() != tool['source']:
        raise ValueError('compiler_source_mismatch')
    suite, = json.loads(outcomes[1]['stdout'], object_pairs_hook=package_gate.unique_fields).values()
    tests = suite['test_results']
    if set(tests) != {'test_RecordObservations()'} or tests['test_RecordObservations()']['status'] != 'Success':
        raise ValueError('recorder_incomplete')
    logs = [row for row in tests['test_RecordObservations()']['logs'] if row['topics'] == [EVENT]]
    if len(logs) != 19 or len({row['address'] for row in logs}) != 1:
        raise ValueError('recorder_rows_missing')
    readings = []
    for index, row in enumerate(logs, 1):
        if not re.fullmatch(r'0x[0-9a-f]{320}', row['data']):
            raise ValueError('invalid_recorder_bytes')
        cells = [int(row['data'][start:start + 64], 16) for start in range(2, 322, 64)]
        if cells[0] != index or any(cells[2:]):
            raise ValueError('recorder_order_mismatch')
        readings.append({'row': index, 'value': cells[1]})
    if json.dumps(readings, sort_keys=True) != json.dumps(tool['observations'], sort_keys=True):
        raise ValueError('raw_measurements_mismatch')


def decoded(raw, count):
    values = []
    for line in raw.splitlines():
        status, *cells = line.split()
        if (status not in ('committed', 'cancelled', 'rejected') or len(cells) != 3
                or any(not re.fullmatch(r'[0-9]{1,20}', cell) for cell in cells)):
            raise ValueError('native_frame_invalid')
        balances = [int(cell) for cell in cells]
        if not native_cases.triple(balances):
            raise ValueError('native_width_invalid')
        values.append((status, balances))
    if len(values) != count:
        raise ValueError('native_rows_missing')
    return values


def native(tool, scope, root):
    admission = scope['native_package']
    raw = bounded_read(local_path(root, admission['source'] + '/' + native_cases.MANIFEST), native_cases.MAX_BYTES)
    if sha256(raw).hexdigest() != admission['sha256'] or tool['specification_sha256'] != admission['sha256']:
        raise ValueError('native_source_mismatch')
    package = native_cases.read(raw)
    cases = package['cases' if package['schema'] == 1 else 'transactions']
    rows = [row for row in tool['checks'] if 'observed' in row]
    if len(rows) != len(cases) or [row['case'] for row in rows] != [case['id'] for case in cases]:
        raise ValueError('native_cases_mismatch')
    outputs = {row['tool']: row for row in tool['outcomes']}
    if len(outputs) != len(tool['outcomes']):
        raise ValueError('duplicate_native_output')
    names = set()
    for language in ('go', 'rust'):
        if package['schema'] == 1:
            name = f'native-admitted-{language}-valid'
            names.add(name)
            outcome(outputs[name])
            raw_values = decoded(outputs[name]['stdout'], len(cases))
            summarized = [(row['observed'][language][0], row['observed'][language][1]) for row in rows]
            if raw_values != summarized:
                raise ValueError('raw_measurements_mismatch')
            for control in ('malformed', 'unsupported_version'):
                name = f'native-admitted-{language}-{control}'
                names.add(name)
                outcome(outputs[name], 2)
                if outputs[name]['stdout']:
                    raise ValueError('native_rejection_has_partial_output')
        else:
            previous = package['opening']
            for sequence, row in enumerate(rows):
                name = f'native-journal-{language}-{sequence}'
                names.add(name)
                outcome(outputs[name])
                (status, balances), = decoded(outputs[name]['stdout'], 1)
                summarized = row['observed'][language]
                if status != summarized['status'] or balances != summarized['balances']:
                    raise ValueError('raw_measurements_mismatch')
                for key, state, step in [('previous_sha256', previous, sequence), ('readback_sha256', balances, sequence + 1)]:
                    checkpoint = json.dumps({'balances': state, 'sequence': step, 'package': admission['sha256']}, sort_keys=True).encode()
                    if sha256(checkpoint).hexdigest() != summarized[key]:
                        raise ValueError('native_checkpoint_mismatch')
                previous = balances
    if names != outputs.keys():
        raise ValueError('unexpected_native_outputs')


def check(report, route, root):
    tool_name = 'vyper-admitted' if route == 'vyper' else 'native-admitted'
    tools = [row for row in report['artifact']['observation']['tools'] if row['tool'] == tool_name]
    if len(tools) != 1 or tools[0]['status'] != 'completed':
        return  # The ordinary evaluator retains failed or unavailable execution as incomplete.
    try:
        (vyper if route == 'vyper' else native)(tools[0], report['scope'], root)
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise Blocked('workflow_raw_model_measurements_mismatch') from exc
