"""Compare adapter contract rejection; all child outputs here are explicit process doubles."""
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools'), str(ROOT / 'src')]
from product_acceptance import put
from package_preparation import encoded
from tools.circom_relationships import BindingContext, STATEMENT
from r1cs_reference import BN254_FR


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def measured(name, value, exit_code=0, stderr=''):
    return {'tool': name, 'status': 'completed', 'exit_code': exit_code,
            'stdout': json.dumps(value) if type(value) is dict else value, 'stderr': stderr,
            'wall_ms': 1, 'child_cpu_ms': 1, 'cumulative_child_peak_kib': 1, 'timeout_seconds': 5}


def quint(module, document):
    with TemporaryDirectory() as temporary:
        scratch = Path(temporary)
        runtime = scratch / 'runtime'
        runtime.write_bytes(b'explicit runtime-presence double')
        real_path = Path
        def path(*parts):
            if parts and parts[0] == '/scratch':
                return scratch.joinpath(*parts[1:])
            value = str(parts[0])
            if value.startswith('/scratch/'):
                return scratch / real_path(value).name
            if value.startswith(('/bin/', '/packages/')):
                return runtime
            return real_path(*parts)
        def run(_, name, args, timeout):
            if name == 'quint-opposed':
                (scratch / 'opposed.itf.json').write_bytes(encoded(document))
                return measured(name, '[violation]', 1, 'error: Invariant violated\n')
            return measured(name, '[ok] No violation found')
        with patch.object(module, 'Path', side_effect=path), patch.object(module, 'measured', side_effect=run):
            return module.simulate(None)['status']


def crypto(module, proof, compiler, replay, *, proposed=False):
    with TemporaryDirectory() as temporary:
        scratch = Path(temporary)
        real_path = Path
        def path(*parts):
            value = str(parts[0])
            if value.startswith('/scratch/'):
                return scratch / real_path(value).name
            if value == '/bin':
                name = parts[1]
                return ROOT / 'tools/vault-runtime' / ('circom-2.2.3' if name == 'circom' else name)
            return real_path(*parts)
        def result(name):
            if name == 'circom-groth16':
                return measured(name, proof)
            payload = (scratch / 'circom-replay.json').read_bytes()
            return measured(name, dict(replay, input_sha256=sha256(payload).hexdigest()))
        with patch.object(module, 'Path', side_effect=path):
            if proposed:
                with patch.object(module, '_runtime_ready', return_value=True), \
                        patch.object(module, '_measure', side_effect=lambda _, name, stdin: result(name)):
                    context = BindingContext(BN254_FR, lambda raw: bytes([raw[0] ^ 0x40]) + raw[1:])
                    return module.execute(None, compiler, context)['status']
            with patch.object(module, 'measured', side_effect=lambda _, name, args, timeout: result(name)):
                return module.execute(None, compiler)['status']


def measure():
    old_quint = load('baseline_quint_contract', 'tools/phase26_engines.py')
    import advanced_quint_worker as new_quint
    old_crypto = load('baseline_crypto_contract', 'tools/circom_proof_worker.py')
    new_crypto = load('versioned_crypto_contract', 'research/advanced-program/engine-proposals/circom_proof_worker.py')
    witness = json.loads((ROOT / 'runs/advanced-engine/3520bc0694cb4e2aa3c150e1bac5342c/opposed.itf.json').read_bytes())
    changes = {
        'noncanonical_initial': lambda d: d['states'][0].__setitem__('available', {'#bigint': '2'}),
        'impossible_first_transition': lambda d: d['states'].__setitem__(1, deepcopy(d['states'][-1])),
        'middle_cash_creation': lambda d: d['states'][2].__setitem__('available', {'#bigint': '3'}),
        'duplicate_pending_claim': lambda d: d['states'][2]['pending']['#set'].append({'#bigint': '1'}),
        'changed_variable_declaration': lambda d: d['vars'].append('administrator'),
    }
    rows = []
    for name, change in changes.items():
        document = deepcopy(witness)
        change(document)
        before, after = quint(old_quint, document), quint(new_quint, document)
        rows.append({'profile': 'quint', 'case': name, 'expected': 'failed',
                     'baseline': before, 'versioned': after, 'prevented_incorrect_completion': before == 'completed' and after == 'failed'})
    raw = json.loads((ROOT / 'runs/advanced-engine/92c6933ecffb451ca2f77f15df112e82/stdout.json').read_bytes())
    compiler = dict(raw['tools'][1], statement=deepcopy(STATEMENT))
    proof, replay = [json.loads(row['stdout']) for row in raw['tools'][2]['outcomes']]
    for name, change in {
        'changed_declared_private_inputs': lambda p, r: p['controls'][0].__setitem__('total_left_right', ['12', '6', '6']),
        'changed_declared_public_input': lambda p, r: p['controls'][1].__setitem__('public', 12),
        'boolean_replay_public_zero': lambda p, r: r['public'].__setitem__(3, False),
    }.items():
        changed, repeated = deepcopy(proof), deepcopy(replay)
        change(changed, repeated)
        before = crypto(old_crypto, changed, compiler, repeated)
        after = crypto(new_crypto, changed, compiler, repeated, proposed=True)
        rows.append({'profile': 'circom-proof', 'case': name, 'expected': 'failed',
                     'baseline': before, 'versioned': after, 'prevented_incorrect_completion': before == 'completed' and after == 'failed'})
    if any(not row['prevented_incorrect_completion'] for row in rows):
        raise ValueError('model_contract_contribution_disagreement ' + json.dumps(rows))
    result = {'schema': 1, 'cases': rows, 'prevented_incorrect_completions': len(rows),
              'mode': 'Explicit process doubles; not additional solver or cryptographic runtime measurements.',
              'existing_host_crypto_grader_already_rejects_core_relationship_errors': True,
              'runtime_acceptance': ['runs/advanced-engine/3520bc0694cb4e2aa3c150e1bac5342c/grade.json',
                                     'runs/advanced-engine/92c6933ecffb451ca2f77f15df112e82/grade.json'],
              'implementation_bindings': {path: sha256((ROOT / path).read_bytes()).hexdigest() for path in (
                  'tools/phase26_engines.py', 'tools/circom_proof_worker.py', 'tools/advanced_quint_worker.py',
                  'research/advanced-program/engine-proposals/circom_proof_worker.py', 'tools/advanced_model_contribution.py')}}
    put(ROOT / 'research/advanced-program/engines/model-contribution.json', encoded(result))
    return result


if __name__ == '__main__':
    print(json.dumps(measure()))
