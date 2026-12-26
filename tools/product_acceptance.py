"""Prepare pinned package workflows and independently derived lifecycle expectations."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
import package_gate
import vault
from capability_benchmark import dump


def json_bytes(value):
    return json.dumps(value, indent=2, sort_keys=True).encode() + b'\n'


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise Blocked('product_acceptance_input_changed ' + path.as_posix())
    else:
        with path.open('xb') as stream:
            stream.write(raw)


def prepare():
    source = ROOT / 'assessments/settlement-workflow'
    reference_raw = (ROOT / 'tests/labels/settlement_workflow_reference.py').read_bytes()
    reference = ModuleType('settlement_independent_reference')
    exec(compile(reference_raw, 'settlement_workflow_reference.py', 'exec'), reference.__dict__)
    labels = reference.expected()
    packages, workflow_records = {}, {}
    for variant in ('accepted', 'broken', 'compile-failure'):
        folder = source if variant == 'accepted' else ROOT / ('assessments/settlement-' + variant)
        if variant != 'accepted':
            for name in ('README.md', 'contracts/SettlementBook.sol', 'checks/Observe.t.sol'):
                data = (source / name).read_bytes()
                if name.endswith('SettlementBook.sol'):
                    old, new = ((b'require(ok, "callback rejected");', b'if (!ok) return;') if variant == 'broken'
                                else (b'uint public cash;', b'uint public cash = ;'))
                    assert data.count(old) == 1
                    data = data.replace(old, new)
                put(folder / name, data)
        specification = {'schema': 1, 'checks': [{'property': f'FLOW-{index:02}', 'operator': 'equal',
            'origin': 'independent_reference', 'symbol': 'settle',
            'assumptions': 'Recording schema only. Policy comparison is in the separately approved workflow plan.'}
            for index in range(1, 65)], 'limitations': ['Raw quantities only; recorder operands do not define expected behavior.']}
        put(folder / 'specification.json', json_bytes(specification))
        pins = lambda names: {name: sha256((folder / name).read_bytes()).hexdigest() for name in names}
        manifest = {'schema': 2, 'compiler': '0.8.30', 'build': 'solc', 'source_root': 'contracts',
                    'sources': pins(['contracts/SettlementBook.sol']), 'tests': pins(['checks/Observe.t.sol']),
                    'documentation': pins(['README.md', 'specification.json']), 'review': 'recorded_relations',
                    'category': 'raw-measurements', 'specification': 'specification.json', 'scan': None}
        put(folder / 'assessment.json', json_bytes(manifest))
        pin = sha256((folder / 'assessment.json').read_bytes()).hexdigest()
        project = 'product-settlement-' + variant
        relative = folder.relative_to(ROOT).as_posix()
        scope = package_gate.make_scope(ROOT, project, relative, pin)
        package = {'project': project, 'manifest_sha256': pin, 'route': 'solidity',
                   'input_sha256': vault.input_digest(ROOT, 'vault-package', scope),
                   'measurements': {name: {'property': f'FLOW-{index:02}',
                                          'unit': 'status' if any(word in name for word in ('accepted', 'paid', 'head', 'consumed', 'completed'))
                                                  and not any(word in name for word in ('credit', 'received')) else 'settlement-unit',
                                          'origin': 'independent_reference'}
                                    for index, (name, _) in enumerate(labels, 1)}}
        # Completed counts and queue scan counters use status units only for their own reviewed equality checks.
        checks = []
        for index, (name, expected) in enumerate(labels, 1):
            facts = package['measurements']
            unit = facts[name]['unit']
            requirement = 'callback-redemption-atomicity' if name.startswith(('partial-', 'refunded-', 'failed-', 'repeated-refund')) else 'withdrawal-backpressure'
            checks.append({'id': name, 'package': 'book', 'requirement': requirement, 'purpose': 'assessment',
                'assumptions': 'Three internal-unit claimants; readiness and one receiver recovery are supplied. Batches scan at most 16 original entries.',
                'limit': 'One reviewed lifecycle. No external token transfer, permanent-failure liveness or deployed dependency trust.',
                'when': None, 'assert': {'relation': 'equal', 'left': {'fact': name}, 'right': {'value': expected, 'unit': unit}}})
        for stage in ('reserved', 'refunded', 'outage', 'partial', 'recovered', 'closed'):
            def total(names):
                node = {'fact': names[0]}
                for name in names[1:]:
                    node = {'op': 'sum', 'left': node, 'right': {'fact': name}}
                return node
            for suffix, predicate in [
                ('liability-partition', {'relation': 'equal', 'left': {'fact': stage + '-cash'},
                                        'right': total([stage + '-' + name for name in ('liability', 'credit-a', 'credit-b', 'credit-c')])}),
                ('unit-conservation', {'relation': 'equal', 'left': total([stage + '-' + name for name in ('cash', 'received-a', 'received-b', 'received-c')]),
                                       'right': {'value': 130, 'unit': 'settlement-unit'}})]:
                checks.append({'id': stage + '-' + suffix, 'package': 'book', 'requirement': 'callback-redemption-atomicity',
                    'purpose': 'assessment', 'assumptions': '130 funded internal units, no mint or burn after initial funding.',
                    'limit': 'Snapshot identity over the observed lifecycle only.', 'when': None, 'assert': predicate})
        assertion = {'schema': 2, 'description': 'Independent queued settlement lifecycle and conservation checks.',
                     'packages': {'book': package}, 'checks': checks}
        assertion_path = 'specifications/assurance/product-settlement-' + variant + '.json'
        put(ROOT / assertion_path, json_bytes(assertion))
        workflow = {'schema': 1, 'description': 'Approved local settlement ' + variant + ' workflow.',
                    'assertions': {'path': assertion_path, 'sha256': sha256((ROOT / assertion_path).read_bytes()).hexdigest()},
                    'packages': {'book': {'mode': 'execute', 'source': relative, 'manifest_sha256': pin}},
                    'unassessed': ['Production setup provenance and live deployment behavior are outside these reviewed checks.']}
        workflow_path = 'specifications/workflows/settlement-' + variant + '.json'
        put(ROOT / workflow_path, json_bytes(workflow))
        workflow_records[variant] = {'path': workflow_path, 'sha256': sha256((ROOT / workflow_path).read_bytes()).hexdigest()}
        packages[variant] = {'package': package, 'workflow': workflow}

    # The existing independent plan exercises nine bindings across all eight evidence routes.
    labels25 = json.loads((ROOT / 'tests/labels/p25-multisource.json').read_bytes())
    previous = {'schema': 1, 'description': 'Existing approved multi-environment evidence through the product workflow.',
                'assertions': {'path': labels25['plan'], 'sha256': labels25['plan_sha256']},
                'packages': {alias: {'mode': 'evidence', 'job': row['job'], 'evidence_sha256': row['evidence_sha256']}
                             for alias, row in labels25['bindings'].items()},
                'unassessed': ['Arbitrary native source compilation, custom Solana programs, Move and Cairo remain unsupported.']}
    path = 'specifications/workflows/multi-environment.json'
    put(ROOT / path, json_bytes(previous))
    workflow_records['multi-environment'] = {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}
    result = {'schema': 1, 'reference_sha256': sha256(reference_raw).hexdigest(), 'workflows': workflow_records,
              'correction': {'defective': 'broken', 'corrected': 'accepted',
                             'change': 'Require callback success inside the isolated delivery subcall so failure rolls back both ledgers.'}}
    dump(ROOT / 'research/product-cycle1/inputs.json', result)
    return result


if __name__ == '__main__':
    print(json.dumps(prepare(), sort_keys=True))
