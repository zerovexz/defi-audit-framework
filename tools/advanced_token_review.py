"""Independent acceptance of captured token candidate behavior, without compatibility promotion."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding, reviewed
import advanced_token_base as token
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put
import token_base_evidence as evidence

NAME = 'adv-token-base-captured-runtime-v4'
BASE = token.BASE


def regrade():
    approval, pin = token.approval()
    marker = json.loads((BASE / 'latest.json').read_bytes())
    for reference in marker.values():
        if binding(reference['path']) != reference:
            raise Blocked('token_original_receipt_changed')
    original = json.loads((ROOT / marker['stdout']['path']).read_bytes())
    if (original['status'] != 'observed' or original['exit_code'] != 0 or original['stderr']
            or original['binding'] != approval or not original['containment']
            or not all(value is True for value in original['containment'].values())):
        raise Blocked('token_captured_execution_incomplete')
    frozen = json.loads((BASE / 'freeze.json').read_bytes())
    for key in ('cases', 'reference', 'policy', 'abi_source'):
        if binding(frozen[key]['path']) != frozen[key]:
            raise Blocked('token_frozen_input_changed')
    grade = evidence.grade(original['stdout'], frozen['expected'])
    saved = json.loads((ROOT / marker['grade']['path']).read_bytes())
    if grade['status'] != 'matched_candidate' or any(saved[key] != value for key, value in grade.items()):
        raise Blocked('token_original_regrade_disagrees')
    return marker, grade


def prepare():
    marker, grade = regrade()
    source = BASE / 'upstream/src/instruction.rs'
    lines = source.read_text(encoding='utf-8').splitlines()
    excerpts = []
    for start, end in ((603, 627), (650, 667), (798, 824), (874, 897), (1080, 1166), (1226, 1258)):
        excerpts.extend(f'{number}: {lines[number-1]}' for number in range(start, end + 1))
    path = 'research/advanced-program/solana/token-base-v4/instruction-api-review.txt'
    put(ROOT / path, ('\n'.join(excerpts) + '\n').encode())
    paths = ['specifications/financial/advanced-token-candidate.md', 'src/token_base_evidence.py',
        'fixtures/advanced-token-base/harness.rs', 'tools/advanced_token_base.py',
        'tools/token_base_worker.py', 'tools/run_token_base.sh', 'tools/build_token_base_host.sh',
        'tools/advanced_token_review.py', 'research/advanced-program/solana/token-base-v4/sources.json',
        'research/advanced-program/solana/token-base-v4/approval.json',
        'research/advanced-program/solana/token-base-v4/upstream/src/state.rs',
        'research/advanced-program/solana/token-base-v4/upstream/src/error.rs',
        'research/advanced-program/solana/token-base-v4/upstream/litesvm-loader-blockhash-api.txt',
        'research/advanced-program/solana/token-base-v4/host.json', path,
        marker['stdout']['path'], marker['grade']['path']]
    host = json.loads((BASE / 'host.json').read_bytes())
    paths.append(host['build']['path'])
    return save(NAME, 'openai',
        'ROLE: independent candidate source/policy/runtime evidence adjudicator.\n'
        'SCOPE: explicit retained SPL Token3.5.0-named ELF under Tokenkeg and legacy BPFLoader2 '
        'with pinned LiteSVM0.15.2. This is candidate behavior characterization, never general token '
        'compatibility, binary-source equivalence or redistribution qualification.\n'
        'OUTPUT: JSON {decisions:{acceptance:accept_bounded|reject|incomplete,candidate_measurement:same},'
        'blockers:[],findings:[],limits:[]}. Inspect independently authored raw observer and locally authored '
        'separate frozen reference, supplied source ABI, containment and original runtime output. '
        'Expected labels frozen before execution; raw observer reads no expected values. '
        '16 transactions (8 accepted/8 rejected),48 before/after-simulation/after-send snapshots,225 '
        'top-level comparisons. A snapshot comparison compares complete tracked account arrays, '
        'not225 independent scalar token values. Derive init fields and mint/transfer/burn/supply/close '
        'effects independently from the source layouts. Confirm failed second instruction rolls back '
        'a successful first transfer, missing signer/wrong authority/decimals/mint/insufficient/nonzero '
        'close/reinit reject, native fees charged and closed account rent returned. '
        'Simulation post_accounts retained but not separately regraded: no implied coverage. '
        'Compiler/observer/ELF source mappings are local pins, not independent authenticated '
        'reproducible builds; binary bytes absent from this text packet. Check explicit loader avoids '
        'mainnet feature selecting another Tokenkeg program. Mainnet feature set is pinned via exact '
        'LiteSVM graph, not claimed current cluster equivalence. SDK/binary-specific notices and source '
        'build linkage remain open. Any acceptance must preserve token_compatibility_qualified:false.\n'
        'RULES: Do not guess, claim execution or count raw metadata as reviewed behavior. Quote supplied '
        'source/observation for findings.\nBLOCKED: exact candidate evidence defect; independent '
        'other work continues.\nBUDGET:<=1000 words.', paths,
        {'local_regrade': grade, 'frozen': binding('research/advanced-program/solana/token-base-v4/freeze.json'),
         'original_receipts': marker, 'raw_binary_inspected_by_reviewer': False})


def publish():
    packet, response, review = reviewed(NAME)
    if response['decisions'].get('candidate_measurement') != 'accept_bounded' or response.get('blockers'):
        raise Blocked('token_candidate_review_veto')
    marker, grade = regrade()
    if marker != packet['evidence']['original_receipts'] or grade != packet['evidence']['local_regrade']:
        raise Blocked('token_reviewed_measurement_changed')
    value = {'schema': 1, 'status': 'accepted_bounded_candidate_measurement',
        'review': {'id': NAME, **review}, 'original': marker, 'regraded': grade,
        'decisions': response['decisions'], 'findings': response['findings'], 'limits': response['limits'],
        'token_compatibility_qualified': False, 'original_catalog_promotion': False,
        'local_adjudication': ['Full captured runtime regraded against frozen source/reference/policy and unchanged original expectations.',
            '16 transactions comprise8 accepted and8 rejected outcomes;48 snapshots are full tracked account arrays.',
            'Public release ABI source retained with archive checksum; no ELF/source-build equivalence or binary notices qualification.']}
    put(BASE / 'candidate-acceptance-v4.json', encoded(value))
    return {'status': value['status'], 'transactions': grade['transactions'], 'token_compatibility_qualified': False}


if __name__ == '__main__':
    print(json.dumps({'prepare': prepare, 'publish': publish}[sys.argv[1]]()))
