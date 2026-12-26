"""Extract exact allowlisted proposals from completed independent dispatches, never run them."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import reviewed, binding
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put

ALLOW = {'adv-durable-settlement-implementation': {'src/durable_settlement.py'},
         'adv-sbf-cpi-implementation': {'assessments/advanced-sbf-cpi/src/lib.rs'}}


def extract(name):
    _, response, provenance = reviewed(name, accepted=False)
    files = response['files']
    if len(files) != len(ALLOW[name]) or {f['path'] for f in files} != ALLOW[name]:
        raise Blocked('batch4_file_scope')
    for file in files:
        content = file['content'].encode()
        if len(content) > 65536:
            raise Blocked('batch4_file_bound')
        if file['path'].endswith('.py'):
            ast.parse(content, file['path'])
        put(ROOT / file['path'], content)
    record = {'schema': 1, 'assignment': name, 'dispatch_status': 'completed', 'provenance': provenance,
        'files': [binding(f['path']) for f in files], 'status': 'untrusted_proposal_extracted_not_executed'}
    put(ROOT / 'research/advanced-program/proposals' / (name + '-extracted.json'), encoded(record))
    return record


if __name__ == '__main__':
    print(json.dumps(extract(sys.argv[1])))
