"""Create a minimal local source control and retain the externally proposed supplemental cases."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'),str(ROOT / 'src')]
from package_preparation import encoded
from product_acceptance import put
import solana_native


def prepare():
    source = ROOT / 'assessments/solana-ledger'
    original = (source / 'processor.rs').read_text()
    check = '    if !instruction.is_instruction_account_signer(0)? {\n        return Err(InstructionError::Custom(3));\n    }\n'
    if original.count(check)!=1:
        raise ValueError('source control anchor changed')
    destination = ROOT / 'assessments/solana-ledger-no-signer'
    put(destination / 'processor.rs',original.replace(check,'').encode())
    put(destination / 'cases.json',(source / 'cases.json').read_bytes())
    request = json.loads((source / solana_native.MANIFEST).read_bytes())
    request['files']['processor.rs'] = sha256((destination / 'processor.rs').read_bytes()).hexdigest()
    put(destination / solana_native.MANIFEST,encoded(request))
    return {'source':destination.relative_to(ROOT).as_posix(),'manifest_sha256':sha256(encoded(request)).hexdigest(),
        'expected':'Missing-signer operation commits; independent grader must reject the changed source behavior.'}


if __name__ == '__main__':
    print(json.dumps(prepare()))
