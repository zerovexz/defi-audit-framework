"""Bind completed independent decisions to exact original local observations and policies."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'tools')]
from advanced_acceptances import binding, reviewed
from advanced_history_supplement import citations
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import assurance_profiles


def early():
    name = 'adv-history-corrected-supplement-adjudication'
    packet, response, review = reviewed(name)
    path = 'research/advanced-program/history/early-sources/locally-adjudicated-supplement.json'
    proposal = json.loads((ROOT/path).read_bytes())
    ids = {r['candidate'] for r in proposal['records']}
    if (response['decisions'].get('source_supplement') != 'accept_bounded' or response.get('blockers')
            or {r['candidate'] for r in response['records']} != ids or len(response['records']) != len(ids)
            or any(r['decision'] != 'accept_bounded' or r['corrections'] for r in response['records'])):
        raise Blocked('early_corrected_review_not_accepted')
    ledger = json.loads((ROOT/'research/advanced-program/history/early-sources/source-ledger.json').read_bytes())
    checked = citations(proposal['records'], ledger)
    for p, pin in proposal['trusted_index_preserved'].items():
        if binding(p)['sha256'] != pin:
            raise Blocked('early_active_retrieval_changed')
    value = {'schema': 1, 'status': 'accepted_source_attributed_supplement', 'review': {'id': name, **review},
        'proposal': binding(path), 'records': proposal['records'], 'source_records': len(ids),
        'distinct_reported_incidents': len({r['incident_id'] for r in proposal['records']}), 'citation_validation': checked,
        'independent_acceptance': True, 'original_dispatches_reclassified': False, 'retrieval_activation_authorized': False,
        'trusted_index_preserved': proposal['trusted_index_preserved'], 'limits': response['limits']}
    destination = 'research/advanced-program/history/early-sources/accepted-corrected-supplement.json'
    put(ROOT/destination, encoded(value))
    return {'publication': destination, 'source_records': len(ids), 'independent_acceptance': True}


def runtime(profile):
    mapping = {'durable': ('durable_settlement','durable-settlement','bridge/durable'),
               'cpi': ('sbf_cpi','sbf-cpi','solana/cpi'),
               'stable': ('stable_entitlements',None,'stableswap/entitlements')}
    decision, cli, directory = mapping[profile]
    name = 'adv-batch4-'+profile+'-runtime-review'
    packet, response, review = reviewed(name)
    if response['decisions'].get(decision) != 'accept_bounded' or response.get('blockers'):
        raise Blocked('runtime_review_veto')
    if cli:
        graded = assurance_profiles.read(ROOT, cli)
        if graded['status'] != 'verified':
            raise Blocked('runtime_regrade_failed')
    else:
        from advanced_stable_entitlements import grade
        graded = [grade(v) for v in ('clean','exit-history','allowance-open')]
        if (graded[0]['status'] != 'verified' or graded[1]['financial_status'] != 'mismatch'
                or graded[1]['allowance_status'] != 'verified' or graded[2]['financial_status'] != 'verified'
                or graded[2]['allowance_status'] != 'mismatch'):
            raise Blocked('entitlement_control_expectation')
    value = {'schema': 1, 'status': 'accepted_bounded', 'review': {'id': name, **review},
        'decisions': response['decisions'], 'regraded': graded, 'original_gate_closed': False,
        'review_findings': response['findings'], 'limits': response['limits'],
        'local_adjudication': [
            'All supplied packet file hashes and completed authorized receipt/response bindings rechecked.',
            'Original runtime bytes independently regraded locally; advisory reviewer did not execute them.',
            'Reviewed freeze digest binds expectations for this accepted publication; acceptance is not a generic execution approval.',
            'No original milestone grading key or active retrieval binding changed.']}
    destination = 'research/advanced-program/'+directory+'/acceptance-batch4.json'
    put(ROOT/destination, encoded(value))
    return {'publication': destination, 'status': value['status']}


if __name__ == '__main__':
    print(json.dumps(early() if sys.argv[1] == 'early' else runtime(sys.argv[1])))
