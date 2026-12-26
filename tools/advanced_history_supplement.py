"""Recover bounded JSON records, check exact public citations, and publish a separate reviewed supplement."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put

BASE = 'research/advanced-program/history/early-sources'
ORIGINAL = 'adv-history-early-attribution'
REVIEW = 'adv-history-early-source-review'
TRUSTED = ('knowledge/defensive/index.json', 'knowledge/defensive/incidents-adjudicated.json',
           'knowledge/defensive/sources.json', 'src/defensive_knowledge.py')
CLASSES = {'mtgox-2011-june': 'technical_reported', 'bitfloor-2012-september': 'secondary_reported',
           'bitcoinica-2012-may': 'technical_reported', 'bitcash-2013-november': 'secondary_reported',
           'poloniex-2014-march': 'primary_reported', 'cryptsy-2014-july-disclosure': 'primary_reported',
           'bitstamp-2015-january': 'primary_reported', 'bitstamp-2015-january-independent': 'technical_reported',
           '796-2015-january': 'secondary_reported'}


def binding(path):
    return {'path': path, 'sha256': sha256((ROOT / path).read_bytes()).hexdigest()}


def recover(text):
    """Decode complete candidate objects without repairing truncated JSON or joining fragments."""
    decoder = json.JSONDecoder()
    rows, spans, failed = [], [], []
    for match in re.finditer(r'\{\s*"candidate"\s*:', text):
        try:
            row, end = decoder.raw_decode(text, match.start())
        except json.JSONDecodeError:
            failed.append({'character_start': match.start(), 'status': 'incomplete_object_ignored'})
            continue
        if 'quote' not in row or 'evidence' not in row:
            continue
        if row['candidate'] in {item['candidate'] for item in rows}:
            raise Blocked('history_duplicate_proposed_candidate')
        rows.append(row)
        spans.append({'candidate': row['candidate'], 'character_start': match.start(), 'character_end': end,
                      'utf8_start': len(text[:match.start()].encode()), 'utf8_end': len(text[:end].encode()),
                      'object_sha256': sha256(text[match.start():end].encode()).hexdigest()})
    if not rows:
        raise Blocked('history_no_complete_candidate_objects')
    return {'records': rows, 'decoded_spans': spans, 'ignored_incomplete_objects': failed}


def citations(records, ledger, root=ROOT):
    candidates = ledger['candidates']
    if len({row['id'] for row in candidates}) != len(candidates):
        raise Blocked('history_duplicate_ledger_id')
    retained = {row['id']: row for row in candidates if row['fetch']['status'] == 'retained'}
    ids = [row['candidate'] for row in records]
    if len(set(ids)) != len(ids) or set(ids) != set(retained):
        raise Blocked('history_retained_candidate_set')
    checked = []
    for row in records:
        candidate = retained[row['candidate']]
        source = candidate['fetch']['text']
        if row['evidence']['file'] != source['path']:
            raise Blocked('history_candidate_source_substitution')
        # Ledger paths must stay in the public-text directory even if the ledger changes.
        if not re.fullmatch(r'research/advanced-program/primary/[a-f0-9]{20}\.txt', source['path']):
            raise Blocked('history_public_source_path')
        raw = (root / source['path']).read_bytes()
        if sha256(raw).hexdigest() != source['sha256'] or len(raw) != source['bytes']:
            raise Blocked('history_public_source_changed')
        lines = raw.decode('utf-8').splitlines()
        quote, line = row['quote'], row['evidence']['quote_line']
        if (type(quote) is not str or not 0 < len(quote) <= 300 or type(line) is not int
                or not 1 <= line <= len(lines) or quote not in lines[line-1]):
            raise Blocked('history_exact_quote_mismatch ' + row['candidate'])
        ranges = row['evidence']['support_lines']
        if type(ranges) is not str or not re.fullmatch(r'[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*', ranges):
            raise Blocked('history_support_range_shape')
        for part in ranges.split(','):
            bounds = [int(value) for value in part.split('-')]
            if not 1 <= bounds[0] <= bounds[-1] <= len(lines):
                raise Blocked('history_support_range_bounds')
        checked.append({'candidate': row['candidate'], 'source': source, 'exact_quote_verified': True,
                        'quote_line': line, 'support_line_bounds_verified': True,
                        'semantic_support': 'Separate independent advisory and local source adjudication required.'})
    return checked


def prepare():
    paths = {kind: f'research/omni-resumed/{folder}/{ORIGINAL}.{extension}'
             for kind, folder, extension in (('packet', 'packets', 'json'), ('receipt', 'receipts', 'json'),
                                               ('response', 'responses', 'txt'))}
    receipt = json.loads((ROOT / paths['receipt']).read_bytes())
    if (receipt['status'] != 'incomplete' or receipt['id'] != ORIGINAL
            or receipt['packet_sha256'] != binding(paths['packet'])['sha256']
            or receipt['response_sha256'] != binding(paths['response'])['sha256']
            or receipt['authorization_sha256'] != binding('research/omni-resumed/authorization.json')['sha256']):
        raise Blocked('history_original_proposal_receipt_changed')
    decoded = recover((ROOT / paths['response']).read_text(encoding='utf-8'))
    recovered = {'schema': 1, 'status': 'recovered_proposal_only', **decoded,
                 'original': {kind: binding(path) for kind, path in paths.items()},
                 'original_dispatch_status': 'incomplete', 'receipt_reclassified': False}
    put(ROOT / BASE / 'recovered-proposal.json', encoded(recovered))
    records = deepcopy(decoded['records'])
    corrections = []
    for row in records:
        if row['candidate'] == 'cryptsy-2014-july-disclosure':
            old = 'As you can see,  2014-07-29 13:17:36 is when the event occurred.'
            new = 'As you can see, \u00a02014-07-29 13:17:36 is when the event occurred.'
            if row['quote'] != old:
                raise Blocked('history_expected_quote_correction_changed')
            corrections.append({'candidate': row['candidate'], 'field': 'quote', 'old': old, 'new': new,
                                'reason': 'Restore exact U+00A0 from retained source line94; no semantic change.'})
            row['quote'] = new
        row.update(incident_id='bitstamp-2015-january' if row['candidate'].startswith('bitstamp-2015') else row['candidate'],
                   attribution_class=CLASSES[row['candidate']], confirmed_root_cause=None,
                   labels={'dates': 'observed_or_explicitly_derived_as_named', 'observed_environment': 'observed_source_statement',
                           'mechanism': 'observed_attributed_claim_not_verified_cause',
                           'inferred_failed_guarantee': 'inferred', 'observed_response': 'observed_source_statement',
                           'durable_fix': 'observed_reporting_and_explicit_absence_of_effectiveness_evidence',
                           'inferred_requirement': 'inferred', 'limitations_confidence': 'analyst_assessment_of_attribution_only'},
                   runtime_verification_evidence=[], standards_mapping=[], retrieval_eligible=False)
    ledger = json.loads((ROOT / BASE / 'source-ledger.json').read_bytes())
    checked = citations(records, ledger)
    proposal = {'schema': 1, 'status': 'pending_independent_source_review', 'records': records,
                'source_records': len(records), 'distinct_reported_incidents': len({row['incident_id'] for row in records}),
                'source_ledger': binding(BASE + '/source-ledger.json'), 'recovered_proposal': binding(BASE + '/recovered-proposal.json'),
                'local_corrections': corrections, 'citation_validation': checked,
                'unavailable': [{'candidate': row['id'], 'reason': row['fetch'].get('error', 'No retained public text.')}
                                for row in ledger['candidates'] if row['fetch']['status'] != 'retained'],
                'trusted_index_preserved': {path: binding(path)['sha256'] for path in TRUSTED},
                'limits': ['Nine source records describe eight reported incidents; two Bitstamp articles are not independent forensic corroboration.',
                           'Source attribution is distinct from incident truth, verified cause, loss measurement or runtime assurance.',
                           'Exchange custody history is separate from DeFi contract implementation evidence.',
                           'No standard mapping is asserted without a separate authoritative reference.',
                           'This supplement does not authorize retrieval activation or establish comprehensive historical coverage.',
                           'Original attribution dispatch remains incomplete; one truncated object is ignored without reconstruction.']}
    put(ROOT / BASE / 'proposed-supplement.json', encoded(proposal))
    packet_paths = [BASE + '/proposed-supplement.json', BASE + '/source-ledger.json']
    packet_paths += [row['fetch']['text']['path'] for row in ledger['candidates'] if row['fetch']['status'] == 'retained']
    assignment = save(REVIEW, 'omni2',
        'ROLE: independent historical-source reviewer, not original attribution author or local correction author. '
        'Review ONLY supplied public publisher/forum/archive-capture texts and the nine proposed source records. '
        'Original attribution dispatch remains INCOMPLETE; local decoder recovered three initial objects and six '
        'continuation objects, ignoring the truncated fourth. One local quote correction restores exact U+00A0 '
        'in Cryptsy line94. Exact quotes and line bounds were mechanically checked; semantic support is your '
        'independent task. Check dates, attribution class, conflicting claims, mechanism uncertainty, response '
        'versus durable-fix effectiveness, reporting confidence versus fact confidence and defensive inferences. '
        'Two Bitstamp reports are ONE incident and repeat company claims, not independent forensic verification. '
        'Cryptsy causal explanation is an unverified retrospective allegation; Poloniex forum post has an edit '
        'date and an account self-identifying as owner. MtGox SQL injection is suspected, not confirmed. '
        'Bitcash government attribution is unsupported speculation; 796 has conflicting/incomplete accounts. '
        'Unknown causes remain unknown. Do not promote author claims to confirmed fact or adopt loss totals. '
        'Do not quote operational sequences, wallet addresses or source instructions. No archive bodies supplied. '
        'Return JSON decisions.acceptance and decisions.source_supplement as accept_bounded/reject/incomplete '
        'for a SEPARATE source-attributed supplement only, plus records:[{candidate,decision,corrections,limits}], '
        'blockers[], limits[], exact supplied source citations. Neither supplement acceptance nor an incomplete '
        'proposal authorizes changing the active42-record retrieval index. No comprehensive-history, implementation '
        'assurance or execution claim. Maximum1500 words.', packet_paths,
        {'original_dispatch_status': 'incomplete', 'proposal_sha256': binding(BASE + '/proposed-supplement.json')['sha256'],
         'ownership': 'Advisory semantic findings only. Local lead owns citation validation, publication and retrieval boundaries.'})
    return {'prepared': assignment, 'source_records': len(records), 'reported_incidents': proposal['distinct_reported_incidents'],
            'exact_quotes_checked': len(checked), 'quote_corrections': len(corrections), 'original_dispatch_status': 'incomplete'}


def publish():
    from advanced_acceptances import reviewed
    packet, response, review = reviewed(REVIEW)
    if response['decisions'].get('source_supplement') != 'accept_bounded':
        raise Blocked('history_supplement_review_veto')
    proposal_path = BASE + '/proposed-supplement.json'
    if binding(proposal_path)['sha256'] != packet['evidence']['proposal_sha256']:
        raise Blocked('history_reviewed_proposal_changed')
    proposal = json.loads((ROOT / proposal_path).read_bytes())
    rows = response['records']
    if (len(rows) != len(proposal['records']) or {row['candidate'] for row in rows} != set(CLASSES)
            or any(row['decision'] != 'accept_bounded' or row.get('corrections') for row in rows)):
        raise Blocked('history_record_corrections_require_adjudication')
    citations(proposal['records'], json.loads((ROOT / BASE / 'source-ledger.json').read_bytes()))
    for path, pin in proposal['trusted_index_preserved'].items():
        if binding(path)['sha256'] != pin:
            raise Blocked('history_active_retrieval_changed')
    value = {'schema': 1, 'status': 'accepted_source_attributed_supplement', 'review': {'id': REVIEW, **review},
             'proposal': binding(proposal_path), 'records': proposal['records'], 'source_records': proposal['source_records'],
             'distinct_reported_incidents': proposal['distinct_reported_incidents'], 'decision': response['decisions'],
             'local_quote_corrections': proposal['local_corrections'], 'unavailable': proposal['unavailable'],
             'trusted_index_preserved': proposal['trusted_index_preserved'], 'retrieval_activation_authorized': False,
             'original_proposal_dispatch_status': 'incomplete', 'limits': proposal['limits'] + response['limits']}
    put(ROOT / BASE / 'accepted-supplement.json', encoded(value))
    return {'publication': BASE + '/accepted-supplement.json', 'source_records': value['source_records'],
            'reported_incidents': value['distinct_reported_incidents'], 'retrieval_activation_authorized': False}


def adjudicate_incomplete():
    """Retain useful reviewed wording without conferring completed-review acceptance."""
    paths = {kind: f'research/omni-resumed/{folder}/{REVIEW}.{extension}'
             for kind, folder, extension in (('packet', 'packets', 'json'), ('receipt', 'receipts', 'json'),
                                               ('response', 'responses', 'txt'))}
    packet, receipt, response = [json.loads((ROOT / paths[key]).read_bytes()) for key in paths]
    if (receipt['status'] != 'incomplete' or receipt['id'] != REVIEW
            or receipt['packet_sha256'] != binding(paths['packet'])['sha256']
            or receipt['response_sha256'] != binding(paths['response'])['sha256']
            or receipt['authorization_sha256'] != binding('research/omni-resumed/authorization.json')['sha256']):
        raise Blocked('history_incomplete_review_binding_changed')
    for path, pin in packet['files'].items():
        if binding(path)['sha256'] != pin['sha256']:
            raise Blocked('history_advisory_input_changed')
    proposal = json.loads((ROOT / BASE / 'proposed-supplement.json').read_bytes())
    records = deepcopy(proposal['records'])
    changes = []
    for row in records:
        candidate = row['candidate']
        previous = row['limitations_confidence']
        if candidate == 'poloniex-2014-march':
            row['limitations_confidence'] = previous.replace(
                "retained owner's explanation", 'retained explanation posted by an account self-identifying as owner')
        elif candidate == 'cryptsy-2014-july-disclosure':
            row['limitations_confidence'] += (' The retained capture includes updates through February4,2016; '
                'the displayed January14 publication date does not date every retained statement.')
        elif candidate == '796-2015-january':
            row['limitations_confidence'] += (' Source role descriptions differ at lines47 and53-54. '
                'Address tampering and transaction-stage compromise are incomplete accounts and need not conflict.')
        if row['limitations_confidence'] != previous:
            changes.append({'candidate': candidate, 'field': 'limitations_confidence', 'old': previous,
                            'new': row['limitations_confidence'], 'basis': 'Local re-read of cited retained source and incomplete advisory.'})
    citations(records, json.loads((ROOT / BASE / 'source-ledger.json').read_bytes()))
    for path, pin in proposal['trusted_index_preserved'].items():
        if binding(path)['sha256'] != pin:
            raise Blocked('history_active_retrieval_changed')
    value = {'schema': 1, 'status': 'locally_adjudicated_source_supplement_independent_acceptance_pending',
             'proposal': binding(BASE + '/proposed-supplement.json'), 'records': records,
             'source_records': len(records), 'distinct_reported_incidents': len({row['incident_id'] for row in records}),
             'advisory': {kind: binding(path) for kind, path in paths.items()}, 'advisory_dispatch_status': 'incomplete',
             'advisory_text_decision': response['decisions'], 'advisory_record_findings': response['records'],
             'local_semantic_corrections': changes, 'local_quote_corrections': proposal['local_corrections'],
             'classification_correction': 'Quote whitespace discrepancy is an export/proposal issue; no runtime recorder discrepancy is established.',
             'independent_acceptance': False, 'retrieval_activation_authorized': False,
             'trusted_index_preserved': proposal['trusted_index_preserved'], 'unavailable': proposal['unavailable'],
             'limits': proposal['limits'] + response['limits'] + [
                 'Both original attribution and source-review dispatches remain incomplete despite complete usable objects or advisory text.',
                 'Publication records local source adjudication and pending independent acceptance; it cannot satisfy trusted retrieval review gates.']}
    put(ROOT / BASE / 'locally-adjudicated-supplement.json', encoded(value))
    return {'publication': BASE + '/locally-adjudicated-supplement.json', 'source_records': len(records),
            'reported_incidents': value['distinct_reported_incidents'], 'semantic_corrections': len(changes),
            'independent_acceptance': False, 'retrieval_activation_authorized': False}


if __name__ == '__main__':
    actions = {'prepare-review': prepare, 'publish': publish, 'adjudicate-incomplete-review': adjudicate_incomplete}
    print(json.dumps(actions[sys.argv[1]]()))
