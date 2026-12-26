"""Adjudicate completed, authorized source reviews without changing earlier publications."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import defensive_knowledge

BASE = ROOT / 'research/advanced-program'


def binding(path):
    return {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}


def reviewed(name, *, accepted=True):
    paths = {kind: f'research/omni-resumed/{folder}/{name}.{extension}'
             for kind, folder, extension in (('packet', 'packets', 'json'), ('receipt', 'receipts', 'json'),
                                              ('response', 'responses', 'txt'))}
    packet, receipt, response = [json.loads((ROOT / paths[kind]).read_bytes()) for kind in paths]
    auth = binding('research/omni-resumed/authorization.json')['sha256']
    if (receipt['status'] != 'completed' or receipt['id'] != name or packet['id'] != name
            or receipt['provider'] not in ('openai', 'omni2') or packet['provider'] != receipt['provider']
            or receipt['model'] != 'gpt-6.1-sol' or receipt['authorization_sha256'] != auth
            or receipt['endpoint'] != 'https://sub.omniai.cc/v1'
            or receipt['packet_sha256'] != binding(paths['packet'])['sha256']
            or receipt['response_sha256'] != binding(paths['response'])['sha256']):
        raise Blocked('completed_authorized_review_required ' + name)
    if accepted and response.get('decisions', {}).get('acceptance') != 'accept_bounded':
        raise Blocked('independent_review_veto ' + name)
    for path, pin in packet.get('files', {}).items():
        if binding(path)['sha256'] != pin['sha256']:
            raise Blocked('reviewed_file_changed ' + path)
    return packet, response, {kind: binding(path) for kind, path in paths.items()}


def accept_register():
    name = 'adv-register-v2-independent-review'
    packet, response, review = reviewed(name)
    published = binding('research/advanced-program/requirement-register-v2.json')
    if published['sha256'] != packet['evidence']['publication_sha256']:
        raise Blocked('reviewed_register_publication_changed')
    value = {'schema': 2, 'status': 'accepted_bounded', 'review': {'id': name, **review},
             'publication': published, 'decision': response['decisions'],
             'local_validation': {'synthetic_controls_passed': 30, 'wider_conditions': 338, 'local_obligations': 97},
             'historical_milestone': '89/97 preserved; no new gate closure or promotion inferred.',
             'limits': 'Conservative indexing and typed promotion contracts; optional declaration semantics remain lead-reviewed.'}
    put(BASE / 'register-acceptance-v2.json', encoded(value))
    return value


def accept_models():
    name = 'adv-model-engine-integration-review'
    packet, response, review = reviewed(name)
    for mode, row in packet['evidence']['original_runtime'].items():
        grade = row['grade']
        if grade['status'] != 'verified' or response['decisions'].get(mode) != 'accept_bounded':
            raise Blocked('reviewed_model_not_accepted')
        request = row['request']
        for path, pin in request['inputs'].items():
            if binding(path)['sha256'] != pin:
                raise Blocked('executed_model_input_changed ' + path)
        if binding(grade['receipt'] + '/request.json')['sha256'] != grade['request_sha256']:
            raise Blocked('reviewed_model_request_changed')
    value = {'schema': 1, 'status': 'accepted_bounded', 'review': {'id': name, **review},
             'decision': response['decisions'],
             'executed_profiles': {mode: binding(row['grade']['receipt'] + '/grade.json')
                                   for mode, row in packet['evidence']['original_runtime'].items()},
             'limits': response['limits'], 'incomplete_proposal_receipts_preserved': True}
    put(BASE / 'engines/model-acceptance.json', encoded(value))
    return value


def accept_bridge():
    name = 'adv-bridge-recovery-runtime-review'
    packet, response, review = reviewed(name)
    if response['decisions'].get('bridge_accounting') != 'accept_bounded':
        raise Blocked('bridge_independent_review_veto')
    frozen = binding('research/advanced-program/bridge/freeze.json')
    if frozen['sha256'] != packet['evidence']['frozen_reference_sha256']:
        raise Blocked('reviewed_bridge_reference_changed')
    from advanced_bridge_assurance import grade
    scenarios = ('tentative-rollback-recovery', 'finality-paused-exits-recovery')
    clean = [grade('clean', scenario) for scenario in scenarios]
    controls = json.loads((BASE / 'bridge/control-results.json').read_bytes())
    if (any(row['status'] != 'verified' for row in clean)
            or any(row['matches_frozen_label'] is not True for row in controls['pairings'])
            or sum(row['status'] == 'mismatch' for row in controls['pairings']) != 5):
        raise Blocked('bridge_runtime_adjudication_mismatch')
    value = {'schema': 1, 'status': 'accepted_bounded', 'review': {'id': name, **review},
             'decision': response['decisions'], 'reference': frozen,
             'clean': clean, 'actions': sum(row['transitions'] for row in clean),
             'state_snapshots': sum(row['state_snapshots'] for row in clean),
             'scalar_state_comparisons': sum(row['transitions'] * 58 for row in clean),
             'controls': binding('research/advanced-program/bridge/control-results.json'),
             'control_pairings': 8, 'discrepancies': 5, 'unexercised_rules': 3,
             'original_gate_closed': False, 'limits': response['limits'], 'measurement_gaps': response['missing']}
    put(BASE / 'bridge/acceptance.json', encoded(value))
    return value


def accept_stableswap():
    name = 'adv-stableswap-shock-runtime-review'
    packet, response, review = reviewed(name)
    if response['decisions'].get('stableswap_shocks') != 'accept_bounded':
        raise Blocked('stable_independent_review_veto')
    frozen = binding('research/advanced-program/stableswap/freeze.json')
    if frozen['sha256'] != packet['evidence']['frozen_sha256']:
        raise Blocked('reviewed_stable_reference_changed')
    from advanced_stable_assurance import VARIANTS, grade
    clean = grade('clean')
    controls = [grade(variant) for variant in VARIANTS[1:]]
    labels = json.loads((BASE / 'stableswap/control-results.json').read_bytes())
    if (clean['status'] != 'verified' or clean['differences'] != 0
            or any(row['status'] != 'mismatch' for row in controls)
            or [row['job'] for row in controls] != [row['job'] for row in labels['pairings']]
            or any(row['matches_frozen_label'] is not True for row in labels['pairings'])):
        raise Blocked('stable_runtime_adjudication_mismatch')
    value = {'schema': 1, 'status': 'accepted_bounded', 'review': {'id': name, **review},
             'decision': response['decisions'], 'reference': frozen, 'clean': clean,
             'controls': controls, 'control_results': binding('research/advanced-program/stableswap/control-results.json'),
             'actions': 19, 'accepted_actions': 13, 'rejected_actions': 6, 'state_snapshots': 39,
             'fields_per_snapshot': 23, 'sampled_assertions': 57, 'root_certificates': 56,
             'original_gate_closed': False, 'implementation_author_independent': False,
             'local_adjudication': [
                 'Rechecked sealed raw clean and all five control transcripts through the existing complete-state grader.',
                 'Independent reviewer received original clean Forge bytes and control summaries, not individual raw control transcripts.',
                 'History control redistributes credits on join only; exit-only credit redistribution remains unexercised.',
                 'Output-down control reverts at its first swap under the invariant-decrease guard; transfers roll back.',
                 'Certificate values and residual signs are checked; stored coefficients, scope labels and iteration counts are not independently validated.'],
             'limits': response['limits'], 'review_measurement_gaps': response['missing']}
    put(BASE / 'stableswap/acceptance.json', encoded(value))
    return value


def accept_bridge_guards():
    name = 'adv-bridge-direct-book-runtime-review'
    packet, response, review = reviewed(name)
    if response['decisions'].get('direct_books') != 'accept_bounded':
        raise Blocked('book_guard_independent_review_veto')
    frozen = binding('research/advanced-program/bridge/direct-books/freeze.json')
    if frozen['sha256'] != packet['evidence']['frozen_sha256']:
        raise Blocked('reviewed_book_guard_reference_changed')
    from advanced_bridge_guard_assurance import BASE as guards, grade, load_frozen
    clean = grade('clean')
    controls = []
    for label in load_frozen()['controls']:
        row = grade(label['variant'])
        details = json.loads((guards / row['name'] / 'full-state-grade.json').read_bytes())
        if (row['status'] != 'mismatch' or row['committed_direct_calls'] != label['expected_committed']
                or any((result['status'] == 'mismatch') != (result['book'] == label['mismatching_book'])
                       for result in details['results'])):
            raise Blocked('book_guard_control_adjudication_mismatch')
        controls.append(row)
    if (clean['status'] != 'verified' or clean['committed_direct_calls'] != 0
            or clean['probes'] != 22 or clean['state_snapshots'] != 44):
        raise Blocked('book_guard_clean_adjudication_mismatch')
    value = {'schema': 1, 'status': 'accepted_bounded', 'review': {'id': name, **review},
             'decision': response['decisions'], 'frozen': frozen, 'clean': clean, 'controls': controls,
             'recorder_provenance': binding('research/advanced-program/bridge/direct-books/recorder-provenance.json'),
             'original_gate_closed': False, 'local_adjudication': [
                 'Sealed clean/source-open/destination-open exports regraded under the reviewed input bindings.',
                 'Independent reviewer received all three original Forge transcripts and their control summaries.',
                 'Eight grader tests comprise baseline, real guard-removal control checks and six tampering tests.',
                 'Both receipt slots appear in29-field snapshots; only receipt0 transitions are exercised.',
                 'Dynamic ABI reader checks alignment and bounds, not canonical offsets, padding, non-overlap or trailing bytes.'],
             'limits': response['limits'], 'review_measurement_gaps': response['missing']}
    put(guards / 'acceptance.json', encoded(value))
    return value


def evaluate_quality():
    name = 'adv-eval-citation-remediation-review'
    _, response, review = reviewed(name, accepted=False)
    public = json.loads((BASE / 'evaluation/heldout-public.json').read_bytes())
    ids = [row['id'] for row in public['cases']]
    public_path = 'research/advanced-program/evaluation/heldout-public.json'
    lines = (ROOT / public_path).read_text(encoding='utf-8').splitlines()
    fields = {row['id']: set(row) for row in public['cases']}
    results = {}
    for arm in ('standalone', 'evidence', 'retrieval'):
        path = f'research/omni-resumed/responses/adv-eval-{arm}.txt'
        rows = json.loads((ROOT / path).read_bytes())['results']
        advisory = next(item['rows'] for item in response['findings'] if item.get('arm') == arm)
        if [row['id'] for row in advisory] != ids:
            raise Blocked('quality_review_row_set')
        counted = Counter()
        locators = []
        for row in rows:
            for citation in row['citations']:
                relative = re.fullmatch(r'(V\d{2})/(policy|implementation|evidence|question)', citation)
                absolute = re.fullmatch(re.escape(public_path) + r'(?:#L(\d+)-L(\d+)|:(\d+)-(\d+))', citation)
                if relative:
                    resolved = relative[1] == row['id'] and relative[2] in fields[relative[1]]
                elif absolute:
                    values = [int(part) for part in absolute.groups() if part is not None]
                    resolved = len(values) == 2 and 1 <= values[0] <= values[1] <= len(lines)
                    # Range is syntactically resolved here; semantic support is the separate advisory judgment.
                else:
                    resolved = False
                locators.append({'id': row['id'], 'citation': citation, 'resolved': resolved})
                counted['locators'] += 1
                counted['resolved_locators'] += resolved
        for row in advisory:
            for key in ('citation_resolves', 'citation_supports_claim', 'remediation_supported', 'unsupported_causal_inference'):
                if type(row[key]) is not bool:
                    raise Blocked('quality_review_nonboolean')
                counted[key] += row[key]
        receipt = json.loads((ROOT / f'research/omni-resumed/receipts/adv-eval-{arm}.json').read_bytes())
        results[arm] = {'dispatch_status': receipt['status'], 'rows': len(rows), **counted,
                        'locators': locators, 'advisory': advisory}
    value = {'schema': 1, 'status': 'bounded_quality_review_adjudicated', 'review': {'id': name, **review},
             'arms': results, 'decisions': response['decisions'], 'limits': response['limits'],
             'executed_remediation': binding('research/advanced-program/remediation/result.json'),
             'retrieval_incremental_correct_answers_over_exact_evidence': 0,
             'scope': 'Citation resolution and independently reviewed policy principles are distinct from the three '
                      'executed educational repairs and from hypothetical answer scoring. No frozen labels changed.'}
    put(BASE / 'evaluation/quality.json', encoded(value))
    return {arm: {key: value for key, value in row.items() if key not in ('locators', 'advisory')}
            for arm, row in results.items()}


if __name__ == '__main__':
    actions = {'register': accept_register, 'models': accept_models, 'evaluation-quality': evaluate_quality,
               'bridge': accept_bridge, 'stableswap': accept_stableswap, 'bridge-guards': accept_bridge_guards}
    print(json.dumps(actions[sys.argv[1]]()))
