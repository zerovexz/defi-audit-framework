"""Prove the immediately preceding Circom output, then replay public evidence separately."""
from hashlib import sha256
import json
from pathlib import Path

from amm_worker import measured


PROGRAMS = {
    'circom': '85342c7ff332d948df7c0c50ecf201e6129349aef550ce873f3c811b79fe53a3',
    'circom-groth16': '6c056d25171b53d289aa505e8f3db105b788ebfbef644defe8eb062e7b41f4f5',
    'circom-replay': '23d2c850ded079ff18e60d95d2439360e73c549b6abb9b08226ed646d733c970',
}


def execute(invoke, compiler):
    row = {'tool': 'circom-proof', 'status': 'failed', 'code': 'circom_proof_mismatch',
           'source': PROGRAMS, 'version': 'gnark 0.16.5 / BN254 Groth16', 'outcomes': []}
    if compiler['tool'] != 'circom-r1cs' or compiler['status'] != 'completed':
        return dict(row, status='blocked', code='circom_artifact_unavailable')
    for name, pin in PROGRAMS.items():
        binary = Path('/bin', name)
        if not binary.is_file() or sha256(binary.read_bytes()).hexdigest() != pin:
            return dict(row, status='unavailable', code='optional_runtime_missing')

    def run(name, stdin=None):
        result = measured(lambda *args: invoke(*args, input_path=stdin), name, ('/bin/' + name,), 5)
        row['outcomes'].append(result)
        if result['status'] != 'completed' or result['exit_code'] != 0 or result['stderr']:
            raise ValueError
        return json.loads(result['stdout'])

    try:
        proof = run('circom-groth16')
        for field in ('r1cs_sha256', 'sym_sha256'):
            if proof[field] != compiler[field]:
                raise ValueError
            row[field] = proof[field]
        items = proof['controls']
        if [item['name'] for item in items] != ['valid', 'wrong_public', 'invalid_proof', 'wrong_equation',
                                                 'zero', 'field_wrap', 'above_byte']:
            raise ValueError
        if items[3]['proof_hex'] != '' or items[3]['outcome'] != 'unsatisfied_constraint_0':
            raise ValueError
        submitted = [item for item in items if item['name'] != 'wrong_equation']
        payload = json.dumps({'vk_hex': proof['vk_hex'], 'proofs': [item['proof_hex'] for item in submitted]},
                             separators=(',', ':')).encode('ascii')
        path = Path('/scratch/circom-replay.json')
        path.write_bytes(payload)
        replay = run('circom-replay', path)
        if (replay['input_sha256'] != sha256(payload).hexdigest() or replay['public'] != [12, 13, 12, 0, 0, 256]
                or replay['verified'] != [True, False, False, True, True, True]
                or any(item['outcome'] != ('verified' if verdict else 'pairing_rejected')
                       for item, verdict in zip(submitted, replay['verified']))):
            raise ValueError
        row.update(status='completed', code='circom_proof_observed',
                   vk_sha256=sha256(bytes.fromhex(proof['vk_hex'])).hexdigest(),
                   checks=[{'property': 'Q28-CIRCOM-GROTH16', 'control': item['name'], 'outcome': item['outcome']}
                           for item in items])
    except (KeyError, ValueError, TypeError, OSError):
        pass
    for field in ('wall_ms', 'child_cpu_ms', 'timeout_seconds'):
        row[field] = sum(result[field] for result in row['outcomes'])
    row['cumulative_child_peak_kib'] = max(result['cumulative_child_peak_kib'] for result in row['outcomes'])
    return row
