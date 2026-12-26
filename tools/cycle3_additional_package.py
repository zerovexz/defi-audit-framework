"""Prepare a separately authored ledger implementation using the same reviewed interface."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from package_preparation import encoded
from product_acceptance import put


def prepare():
    name = 'cycle3-basket-derived'
    for filename in ('contracts/Asset.sol', 'checks/Observe.t.sol'):
        put(ROOT / 'assessments' / name / filename, (ROOT / 'assessments/cycle3-basket' / filename).read_bytes())
    original = json.loads((ROOT / 'research/product-cycle3/input-commitment.json').read_bytes())
    recipe = json.loads((ROOT / original['inputs']['cycle3-basket']['recipe']['path']).read_bytes())
    recipe.update(name=name, project=name, source='assessments/' + name,
                  description='Separately authored derived-supply and computed-pending basket ledger.')
    # Exact same immutable policy, prices, row mapping and independent expectations; no re-labeling.
    policy = original['inputs']['cycle3-basket']['interface']
    assert sha256((ROOT / policy['path']).read_bytes()).hexdigest() == policy['sha256']
    path = 'specifications/preparations/' + name + '.json'
    put(ROOT / path, encoded(recipe))
    record = {'scenario': 'dust-recovery', 'recipe': {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()},
              'interface': policy, 'source_sha256': {file: sha256((ROOT / 'assessments' / name / file).read_bytes()).hexdigest()
                                                  for role in recipe['files'].values() for file in role}}
    result = {'schema': 1, 'inputs': {name: record}, 'values_sha256': original['values_sha256'],
              'reference_sha256': original['reference_sha256'],
              'implementation_difference': 'Supply is derived from issued minus redeemed; pending is computed from remaining claims instead of stored aggregate liability.',
              'reuse': 'Original ordinary-asset source, operation recorder and immutable reviewed policy interface.',
              'limitations': 'Locally authored by the lead; no author-independent external review. Computed pending scans the remaining queue and has no general gas bound.'}
    put(ROOT / 'research/product-cycle3/additional-input-commitment.json', encoded(result))
    return result


if __name__ == '__main__':
    print(json.dumps(prepare()))
