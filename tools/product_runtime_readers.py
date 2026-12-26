"""Attach the qualified Solana and same-artifact proof profiles to the common workflow."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from product_acceptance import put, json_bytes
from capability_benchmark import dump


def prepare():
    packages, bindings, checks = {}, {}, []
    for alias, job, route in [('solana', '42e23e4a89814f6fbc321b6201fc855b', 'solana-system'),
                              ('circuit', 'd8880b5166c0478f899b22061fc54ca1', 'circuit-proof')]:
        report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
        packages[alias] = {'project': report['scope']['project'], 'manifest_sha256': report['scope']['manifest_sha256'],
                           'input_sha256': report['artifact']['input_sha256'], 'route': route, 'measurements': {}}
        bindings[alias] = {'mode': 'evidence', 'job': job, 'evidence_sha256': report['evidence_hash']}
    expectations = {}
    for case in ('success', 'rollback'):
        before = [10**9, 10**9, 10**9] if case == 'success' else [10**9 - 5017, 10**9 + 17, 10**9]
        after = [before[0] - 5000 - (17 if case == 'success' else 0), before[1] + (17 if case == 'success' else 0), before[2]]
        for metric, value in [('payer-before', before[0]), ('payer-after', after[0]),
                              ('recipient-before', before[1]), ('recipient-after', after[1]),
                              ('third-before', before[2]), ('third-after', after[2]),
                              ('fee', 5000), ('committed', int(case == 'success')), ('simulation-unchanged', 1)]:
            label = case + '-' + metric
            unit = 'status' if metric in ('committed', 'simulation-unchanged') else 'lamports'
            packages['solana']['measurements'][label] = {'property': 'P28-SYSTEM-TRANSFER', 'unit': unit,
                'origin': 'independent_reference', 'case': case, 'metric': metric}
            expectations['solana:' + label] = value
    for case, accepted in [('valid', 1), ('wrong_public', 0), ('invalid_proof', 0), ('wrong_equation', 0),
                            ('zero', 1), ('field_wrap', 1), ('above_byte', 1)]:
        label = case.replace('_', '-')
        packages['circuit']['measurements'][label] = {'property': 'Q28-CIRCOM-GROTH16', 'unit': 'status',
            'origin': 'independent_reference', 'case': case, 'metric': 'accepted'}
        expectations['circuit:' + label] = accepted
    for alias, package in packages.items():
        for label, measurement in package['measurements'].items():
            checks.append({'id': alias + '-' + label, 'package': alias,
                'requirement': 'solana-local-accounting' if alias == 'solana' else 'circuit-source-closure',
                'purpose': 'assessment', 'when': None,
                'assumptions': 'Pinned native System Program with supplied synthetic accounts and one-signature fee.' if alias == 'solana'
                               else 'BN254 field equation with the same compiled R1CS and ephemeral setup. No integer range assertion.',
                'limit': 'Existing qualified scenario only; no cluster, SBF/CPI/SPL or production setup provenance.',
                'assert': {'relation': 'equal', 'left': {'fact': label},
                           'right': {'value': expectations[alias + ':' + label], 'unit': measurement['unit']}}})
    plan = {'schema': 2, 'description': 'Qualified original Solana quantities and same-artifact field proof controls.',
            'packages': packages, 'checks': checks}
    path = 'specifications/assurance/product-runtime-readers.json'
    put(ROOT / path, json_bytes(plan))
    workflow = {'schema': 1, 'description': 'Original Solana and circuit proof measurements through common typed readers.',
                'assertions': {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()},
                'packages': bindings,
                'unassessed': ['Production setup trust remains unresolved.', 'Custom Solana programs and live cluster behavior remain unsupported.']}
    file = 'specifications/workflows/runtime-readers.json'
    put(ROOT / file, json_bytes(workflow))
    result = {'schema': 1, 'path': file, 'sha256': sha256((ROOT / file).read_bytes()).hexdigest(), 'expectations': expectations}
    dump(ROOT / 'research/product-cycle1/runtime-reader-inputs.json', result)
    return result


if __name__ == '__main__':
    print(json.dumps(prepare(), sort_keys=True))
