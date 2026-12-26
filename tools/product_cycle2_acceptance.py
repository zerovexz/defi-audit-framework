"""Prepare separate educational inputs and exercise the public package-preparation API."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
import package_preparation as preparation
from product_acceptance import put


def fact(name):
    return {'fact': name}


def total(names):
    value = fact(names[0])
    for name in names[1:]:
        value = {'op': 'sum', 'left': value, 'right': fact(name)}
    return value


def check(name, requirement, left, right, unit):
    return {'id': name, 'requirement': requirement, 'purpose': 'assessment',
            'assumptions': 'Explicit internal accounting units, fixed local inputs and supplied recovery funding.',
            'limit': 'Only the declared educational scenario; no production, general source equivalence or permanent-failure liveness.',
            'when': None, 'assert': {'relation': 'equal', 'left': left,
                                    'right': right if type(right) is dict else {'value': right, 'unit': unit}}}


def prepare():
    reference_path = 'tests/labels/product_cycle2_reference.py'
    raw = (ROOT / reference_path).read_bytes()
    reference = ModuleType('cycle2_expectations')
    exec(compile(raw, reference_path, 'exec'), reference.__dict__)
    provenance = f'Separately maintained arithmetic expectations in {reference_path}; sha256 {sha256(raw).hexdigest()}. Local lead authored; external review pending.'
    inputs = {}

    def publish(name, route, source, measurements, checks, files, *, project=None, order=None, settings=None):
        policy = {'schema': 1, 'description': 'Independent educational accounting and lifecycle assertions.',
                  'route': route, 'provenance': provenance, 'recording_order': order or [],
                  'measurements': measurements, 'checks': checks}
        policy_path = 'specifications/interfaces/' + name + '.json'
        put(ROOT / policy_path, preparation.encoded(policy))
        recipe = {'schema': 1, 'name': name, 'description': 'Prepared educational ' + name + ' execution.',
                  'project': project or name, 'alias': 'package', 'route': route,
                  'profile': 'recorded-relations' if route == 'solidity' else preparation.workflow_runtime.PROFILES[route],
                  'source': source, 'source_root': 'contracts' if route == 'solidity' else None,
                  'files': files, 'settings': settings or preparation.SETTINGS[route],
                  'interface': {'path': policy_path, 'sha256': sha256((ROOT / policy_path).read_bytes()).hexdigest()},
                  'unassessed': ['External specification review, production behavior and unobserved lifecycle paths remain incomplete.']}
        path = 'specifications/preparations/' + name + '.json'
        put(ROOT / path, preparation.encoded(recipe))
        pin = sha256((ROOT / path).read_bytes()).hexdigest()
        before = preparation.prepare(ROOT, path, pin)
        record = {'recipe': {'path': path, 'sha256': pin}, 'preview_sha256': before['preparation_sha256']}
        if before['status'] == 'ready_for_review':
            result = preparation.prepare(ROOT, path, pin, write=True, preview_pin=before['preparation_sha256'])
            record['workflow'] = result['workflow']
        else:
            record['issues'] = before['issues']
        inputs[name] = record

    reserve_names = ['opening-cash', 'opening-liability', 'opening-paid', 'paid-cash', 'paid-liability',
                     'paid-delivered', 'overdraw-accepted', 'rejected-cash', 'rejected-liability', 'rejected-delivered']
    measurements, checks = {}, []
    for index, (name, value) in enumerate(zip(reserve_names, reference.reserve()), 1):
        unit = 'status' if name == 'overdraw-accepted' else 'reserve-unit'
        measurements[name] = {'property': f'RESERVE-{index:02}', 'origin': 'independent_reference', 'unit': unit}
        checks.append(check(name, 'composition-accounting', fact(name), value, unit))
    for stage, cash, debt, paid in [('opening', 'opening-cash', 'opening-liability', 'opening-paid'),
                                    ('paid', 'paid-cash', 'paid-liability', 'paid-delivered'),
                                    ('rejected', 'rejected-cash', 'rejected-liability', 'rejected-delivered')]:
        checks.append(check(stage + '-conservation', 'composition-accounting', total([cash, paid]), 90, 'reserve-unit'))
        checks.append(check(stage + '-reserve', 'composition-accounting',
                            {'op': 'difference', 'left': fact(cash), 'right': fact(debt)}, 30, 'reserve-unit'))
    reserve_files = {'sources': ['contracts/Reserve.sol'], 'tests': ['checks/Observe.t.sol'], 'documentation': []}
    publish('cycle2-reserve', 'solidity', 'assessments/cycle2-reserve', measurements, checks, reserve_files, order=reserve_names)
    publish('cycle2-compiler-rejected', 'solidity', 'assessments/cycle2-reserve', measurements, checks,
            reserve_files, order=reserve_names, settings=dict(preparation.SETTINGS['solidity'], compiler='0.8.31'))

    # A distinct implementation uses 110 starting units. The fixed observer still supplies the same operations.
    measurements, checks = {}, []
    for index, value in enumerate(reference.vyper(), 1):
        name = f'row-{index:02}'
        unit = 'status' if index in (4, 8, 13, 17) else 'settlement-unit'
        measurements[name] = {'property': 'P25-VYPER-SETTLEMENT', 'case': index, 'metric': 'value',
                              'origin': 'independent_reference', 'unit': unit}
        checks.append(check(name, 'vyper-component-settlement', fact(name), value, unit))
    for name, labels, expected in [('first-conservation', ['row-05', 'row-06'], 110),
                                    ('funded-conservation', ['row-12', 'row-06'], 140),
                                    ('closed-conservation', ['row-14', 'row-06', 'row-15'], 140)]:
        checks.append(check(name, 'vyper-component-settlement', total(labels), expected, 'settlement-unit'))
    vyper_files = {'sources': ['Custody.vy', 'Settlement.vy', 'CustodyABI.vyi'], 'tests': [], 'documentation': []}
    publish('cycle2-vyper', 'vyper', 'assessments/cycle2-vyper', measurements, checks, vyper_files)
    for filename in vyper_files['sources']:
        raw = (ROOT / 'assessments/cycle2-vyper' / filename).read_bytes()
        if filename == 'Settlement.vy':
            raw = raw.replace(b'    assert delivered\n', b'    # Educational opposed control consumes the claim after a refused release.\n')
        put(ROOT / 'assessments/cycle2-vyper-opposed' / filename, raw)
    publish('cycle2-vyper-opposed', 'vyper', 'assessments/cycle2-vyper-opposed', measurements, checks, vyper_files)

    limit = reference.LIMIT
    data = {'schema': 1, 'wire_format': 'three-account-u64', 'unit': 'reserve-unit', 'cases': [
        {'id': 'reserve-payout', 'opening': [90, 10, 0], 'commit': True, 'postings': [[0, 1, 25], [1, 2, 7]]},
        {'id': 'rejected-prefix', 'opening': [12, 4, 1], 'commit': True, 'postings': [[0, 1, 6], [2, 0, 2]]},
        {'id': 'cancelled-batch', 'opening': [32, 7, 2], 'commit': False, 'postings': [[0, 2, 11]]},
        {'id': 'overflow-prefix', 'opening': [3, limit - 1, 0], 'commit': True, 'postings': [[0, 1, 2]]},
        {'id': 'bad-account', 'opening': [8, 5, 3], 'commit': True, 'postings': [[0, 3, 1]]},
        {'id': 'success-boundary', 'opening': [2, limit - 1, 0], 'commit': True, 'postings': [[0, 1, 1], [0, 2, 1]]}]}
    put(ROOT / 'assessments/cycle2-native/native-assessment.json', preparation.encoded(data))
    for route in ('native-go', 'native-rust'):
        measurements, checks = {}, []
        for case, (status, balances) in reference.native().items():
            labels = []
            for metric, value in [('committed', int(status == 'committed')), *[(f'account-{i}', n) for i, n in enumerate(balances)]]:
                label = case + '-' + metric
                unit = 'status' if metric == 'committed' else 'reserve-unit'
                measurements[label] = {'property': 'P17-NATIVE-SCHEMA', 'case': case, 'metric': metric, 'unit': unit,
                                       'origin': 'independent_reference'}
                checks.append(check(label, 'native-admitted-schema-compatibility', fact(label), value, unit))
                if metric != 'committed':
                    labels.append(label)
            checks.append(check(case + '-conservation', 'native-admitted-schema-compatibility', total(labels), sum(balances), 'reserve-unit'))
        publish('cycle2-' + route, route, 'assessments/cycle2-native', measurements, checks,
                {'sources': ['native-assessment.json'], 'tests': [], 'documentation': []}, project='cycle2-native')

    # Bind both language selectors to one approved execution rather than replaying both processors twice.
    assertions, bindings, checks = {}, {}, []
    for route in ('native-go', 'native-rust'):
        workflow = json.loads((ROOT / inputs['cycle2-' + route]['workflow']['path']).read_bytes())
        plan = json.loads((ROOT / workflow['assertions']['path']).read_bytes())
        alias = route.removeprefix('native-')
        assertions[alias] = plan['packages']['package']
        bindings[alias] = workflow['packages']['package']
        checks.extend(dict(row, id=alias + '-' + row['id'], package=alias) for row in plan['checks'])
    path = 'specifications/assurance/cycle2-native-pair.json'
    put(ROOT / path, preparation.encoded({'schema': 2, 'description': 'Separate language readings from one approved data execution.',
                                        'packages': assertions, 'checks': checks}))
    workflow = {'schema': 1, 'description': 'Fresh Go and Rust data processor execution with separate assertions.',
                'assertions': {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}, 'packages': bindings,
                'unassessed': ['Supplied native source compilation and external specification review remain incomplete.']}
    path = 'specifications/workflows/cycle2-native-pair.json'
    put(ROOT / path, preparation.encoded(workflow))
    inputs['cycle2-native-pair'] = {'workflow': {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}}

    # Reuse the reviewed System Program measurement selectors, freshly executing their original bounded scenario.
    old = json.loads((ROOT / 'specifications/workflows/runtime-readers.json').read_bytes())
    old_plan = json.loads((ROOT / old['assertions']['path']).read_bytes())
    alias = next(name for name, pack in old_plan['packages'].items() if pack['route'] == 'solana-system')
    measurements = old_plan['packages'][alias]['measurements']
    checks = [{key: value for key, value in row.items() if key != 'package'} for row in old_plan['checks'] if row['package'] == alias]
    publish('cycle2-solana', 'solana-system', None, measurements, checks,
            {'sources': [], 'tests': [], 'documentation': []})
    result = {'schema': 1, 'reference': {'path': reference_path, 'sha256': sha256((ROOT / reference_path).read_bytes()).hexdigest()},
              'inputs': inputs, 'external_review': 'blocked_not_performed', 'provider_calls': 0}
    put(ROOT / 'research/product-cycle2/inputs.json', preparation.encoded(result))
    return result


if __name__ == '__main__':
    print(json.dumps(prepare()))
