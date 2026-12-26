"""Freeze new educational inputs and separate arithmetic labels before runtime evaluation."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from package_preparation import encoded
from product_acceptance import put


REFERENCE = 'tests/labels/cycle3_basket_reference.py'
VARIANTS = {'cycle3-basket': 'dust-recovery', 'cycle3-basket-loss': 'dust-recovery',
            'cycle3-basket-burn': 'dust-recovery', 'cycle3-basket-surplus': 'surplus-recovery',
            'cycle3-basket-compile': 'dust-recovery'}


def fact(name):
    return {'fact': name}


def add(a, b):
    return {'op': 'sum', 'left': a, 'right': b}


def convert(name, source, numerator):
    return {'op': 'convert', 'operand': fact(name), 'from_unit': source, 'unit': 'quote-unit',
            'numerator': numerator, 'denominator': 1, 'rounding': 'floor',
            'basis': 'Explicit educational fixed price: one A unit equals two quote units; one B unit equals one quote unit. No live price or oracle claim.'}


def check(name, left, right, unit, *, when=None):
    return {'id': name, 'requirement': 'stable-basket-recovery', 'purpose': 'assessment',
            'assumptions': 'Two ordinary local assets, fixed A:B quote prices 2:1, B-first FIFO partial redemption; six then four B units supplied as recovery.',
            'limit': 'One bounded educational sequence; aggregate recipient balances, supplied loss/recovery and fixed prices only. Independent peer review pending.',
            'when': when, 'assert': {'relation': 'equal', 'left': left,
                                    'right': right if type(right) is dict else {'value': right, 'unit': unit}}}


def prepare():
    reference = ModuleType('cycle3_basket_reference')
    raw = (ROOT / REFERENCE).read_bytes()
    exec(compile(raw, REFERENCE, 'exec'), reference.__dict__)
    reference_pin = sha256(raw).hexdigest()
    inputs = {}
    labels = {'schema': 1, 'reference': {'path': REFERENCE, 'sha256': reference_pin}, 'scenarios': {},
              'custody': 'Separate local lead-maintained labels, frozen before new execution. No independent external custodian or blinded review.'}
    for scenario in reference.SCENARIOS:
        labels['scenarios'][scenario] = reference.expected(scenario)
    put(ROOT / 'tests/labels/cycle3-basket-values.json', encoded(labels))

    for name, scenario in VARIANTS.items():
        directory = ROOT / 'assessments' / name
        if name != 'cycle3-basket':
            for filename in ('contracts/Asset.sol', 'contracts/Basket.sol', 'checks/Observe.t.sol'):
                source = (ROOT / 'assessments/cycle3-basket' / filename).read_bytes()
                if filename == 'contracts/Basket.sol':
                    changes = {'cycle3-basket-loss': (b'        uint256 assets = backing();',
                                 b'        if (recoveryContributions > 0) return 0;\n        uint256 assets = backing();'),
                               'cycle3-basket-burn': (b'        uint256 reduction = delivered;',
                                 b'        uint256 reduction = claim.remaining;'),
                               'cycle3-basket-compile': (b'        uint256 reduction = delivered;',
                                 b'        uint256 reduction = ;')}
                    if name in changes:
                        old, new = changes[name]
                        assert source.count(old) == 1
                        source = source.replace(old, new)
                if name == 'cycle3-basket-surplus' and filename == 'checks/Observe.t.sol':
                    for old, new in [(b'a.mint(address(basket), 20); b.mint(address(basket), 30);',
                                      b'a.mint(address(basket), 8); b.mint(address(basket), 24);'),
                                     (b'basket.initialize(address(first), 40, address(second), 30);',
                                      b'basket.initialize(address(first), 24, address(second), 16);'),
                                     (b'first.ask(basket, 30); second.ask(basket, 25);',
                                      b'first.ask(basket, 15); second.ask(basket, 12);'),
                                     (b'b.burn(address(basket), 15);', b'b.burn(address(basket), 9);')]:
                        assert source.count(old) == 1
                        source = source.replace(old, new)
                put(directory / filename, source)
        expected = labels['scenarios'][scenario]
        measurements, checks, order = {}, [], []
        for index, (label, value) in enumerate(expected, 1):
            unit = ('asset-a-unit' if label.endswith(('reserve-a', 'paid-a')) else
                    'asset-b-unit' if label.endswith(('reserve-b', 'paid-b')) else
                    'status' if label == 'excess-request-accepted' else 'quote-unit')
            order.append(label)
            measurements[label] = {'property': f'BASKET-{index:02}', 'unit': unit, 'origin': 'independent_reference'}
            checks.append(check(label, fact(label), value, unit))
        config = reference.SCENARIOS[scenario]
        for stage in reference.STAGES:
            a = stage + '-reserve-a'; b = stage + '-reserve-b'
            pa = stage + '-paid-a'; pb = stage + '-paid-b'; supply = stage + '-supply'
            lost = 0 if stage in ('opening', 'queued') else config['loss_b']
            restored = 10 if stage == 'final' else 6 if stage in ('recovery', 'closed') else 0
            checks.append(check(stage + '-a-conservation', add(fact(a), fact(pa)), config['a'], 'asset-a-unit'))
            checks.append(check(stage + '-b-conservation', add(fact(b), fact(pb)), config['b'] - lost + restored, 'asset-b-unit'))
            checks.append(check(stage + '-liability-conservation', add(fact(supply), add(
                convert(pa, 'asset-a-unit', 2), convert(pb, 'asset-b-unit', 1))), sum(config['credits']), 'quote-unit'))
            backing = add(convert(a, 'asset-a-unit', 2), convert(b, 'asset-b-unit', 1))
            residual = {'op': 'max', 'left': {'op': 'difference', 'left': fact(supply), 'right': backing},
                        'right': {'value': 0, 'unit': 'quote-unit'}}
            checks.append(check(stage + '-residual-loss', fact(stage + '-loss'), residual, 'quote-unit'))
        checks.append(check('remaining-queue-applicability', fact('closed-pending'), 1, 'quote-unit', when={
            'relation': 'at_most', 'left': {'value': 1, 'unit': 'quote-unit'}, 'right': fact('closed-pending')}))
        policy = {'schema': 1, 'description': 'Two-asset FIFO redemption, residual loss and partial recovery accounting.',
                  'route': 'solidity', 'provenance': 'Separate exact integer/Fraction policy reference ' + REFERENCE +
                  '; sha256 ' + reference_pin + '; independent peer review pending.',
                  'recording_order': order, 'measurements': measurements, 'checks': checks}
        policy_path = 'specifications/interfaces/' + name + '.json'
        put(ROOT / policy_path, encoded(policy))
        recipe = {'schema': 1, 'name': name, 'description': 'Approved educational two-asset basket ' + name + '.',
                  'project': name, 'alias': 'basket', 'route': 'solidity', 'profile': 'recorded-relations',
                  'source': 'assessments/' + name, 'source_root': 'contracts',
                  'files': {'sources': ['contracts/Asset.sol', 'contracts/Basket.sol'],
                            'tests': ['checks/Observe.t.sol'], 'documentation': []},
                  'settings': {'compiler': '0.8.30', 'evm_revision': 'cancun', 'optimizer': False, 'via_ir': False},
                  'interface': {'path': policy_path, 'sha256': sha256((ROOT / policy_path).read_bytes()).hexdigest()},
                  'unassessed': ['Independent source/specification review, market price trust, live tokens and general liveness are not established.']}
        recipe_path = 'specifications/preparations/' + name + '.json'
        put(ROOT / recipe_path, encoded(recipe))
        inputs[name] = {'scenario': scenario, 'recipe': {'path': recipe_path, 'sha256': sha256((ROOT / recipe_path).read_bytes()).hexdigest()},
                        'interface': recipe['interface'], 'source_sha256': {file: sha256((directory / file).read_bytes()).hexdigest()
                            for names in recipe['files'].values() for file in names}}
    commitment = {'schema': 1, 'values_sha256': sha256((ROOT / 'tests/labels/cycle3-basket-values.json').read_bytes()).hexdigest(),
                  'reference_sha256': reference_pin, 'inputs': inputs, 'labels_state': 'frozen_before_runtime',
                  'independent_external_review': 'not_performed', 'provider_requests': 0}
    put(ROOT / 'research/product-cycle3/input-commitment.json', encoded(commitment))
    return commitment


if __name__ == '__main__':
    result = prepare()
    print(json.dumps({'frozen_packages': list(result['inputs']), 'labels_sha256': result['values_sha256']}))
