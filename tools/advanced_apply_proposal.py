"""Materialize explicitly allowlisted worker proposal text; execution and acceptance are separate."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from package_preparation import encoded


def put(path, raw):
    # Bootstrap application must not import the CLI module currently being replaced.
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise Blocked('proposal_destination_changed ' + path.as_posix())
    else:
        with path.open('xb') as stream:
            stream.write(raw)

ALLOW={
    'adv-cohort-reference':{'references/advanced_cohort.py','specifications/financial/advanced-cohort-review.md'},
    'adv-native-admission':{'src/native_package.py','tools/native_package_entry.py','tools/native_package_runner.sh'},
    'adv-runtime-properties':{'src/sequence_properties.py','tests/test_sequence_properties.py'},
    'adv-engine-candidate-review':{'research/advanced-program/engine-review.json'},
    'adv-concentrated-reference':{'references/advanced_concentrated.py'},
    'adv-concentrated-implementation':{'assessments/advanced-concentrated/contracts/RangePool.sol',
        'assessments/advanced-concentrated/contracts/Asset.sol','assessments/advanced-concentrated/README.md'},
    'adv-cohort-implementation-v2':{'assessments/advanced-cohort/contracts/Cohort.sol','assessments/advanced-cohort/README.md'},
    'adv-register-correction-engineering':{'src/requirement_register.py','tests/test_requirement_register.py'},
    'adv-bridge-recovery-reference':{'references/advanced_bridge.py','specifications/financial/advanced-bridge-review.md'},
    'adv-bridge-recovery-implementation':{'assessments/advanced-bridge/contracts/Bridge.sol','assessments/advanced-bridge/README.md'},
    'adv-stableswap-shock-reference':{'references/advanced_stableswap.py','specifications/financial/advanced-stableswap-review.md'},
}


def materialize(name):
    if name not in ALLOW:raise Blocked('proposal_not_allowlisted')
    base=ROOT/'research/omni-resumed'
    raw=(base/'responses'/(name+'.txt')).read_bytes()
    response=json.loads(raw)
    receipt=json.loads((base/'receipts'/(name+'.json')).read_bytes())
    if sha256(raw).hexdigest()!=receipt['response_sha256']:raise Blocked('worker_response_pin_changed')
    result={'schema':1,'assignment':name,'receipt_status':receipt['status'],
        'response_sha256':receipt['response_sha256'],'acceptance':'untrusted_proposal_only',
        'execution':'not_performed_by_materialization','files':[]}
    seen=set()
    for row in response.get('files',[]):
        path=row['path'];text=row['content']
        if path not in ALLOW[name] or path in seen or type(text) is not str or len(text.encode())>131072:
            raise Blocked('unexpected_proposed_file')
        seen.add(path);put(ROOT/path,text.encode())
        result['files'].append({'path':path,'sha256':sha256(text.encode()).hexdigest()})
    if not seen:raise Blocked('no_usable_files_proposed')
    put(ROOT/'research/advanced-program/proposals'/(name+'.json'),encoded(result))
    return result


if __name__=='__main__':
    if len(sys.argv)!=2:raise Blocked('expected_assignment')
    print(json.dumps(materialize(sys.argv[1])))
