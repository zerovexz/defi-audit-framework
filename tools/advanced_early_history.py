"""Fetch a small explicitly enumerated 2011-2015 public-source extension; archive stays local/read-only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
from milestone_packets import save
import advanced_primary_sources as sources

BASE = ROOT / 'research/advanced-program/history/early-sources'
PUBLIC = [
    {'id': 'mtgox-2011-june', 'url': 'https://www.pcworld.com/article/486888/faked-bitcoins-caused-price-crash-exchange-reveals.html',
     'period': 2011, 'source_type': 'contemporaneous technical report'},
    {'id': 'bitfloor-2012-september', 'url': 'https://www.bbc.co.uk/news/technology-19486695',
     'period': 2012, 'source_type': 'contemporaneous news report'},
    {'id': 'bitcoinica-2012-may', 'url': 'https://arstechnica.com/information-technology/2012/05/bitcoins-worth-87000-plundered/',
     'period': 2012, 'source_type': 'contemporaneous technical report'},
    {'id': 'bitcash-2013-november', 'url': 'https://thehackernews.com/2013/11/bitcashcz-bitcoin-exchange-hacked-money.html',
     'period': 2013, 'source_type': 'contemporaneous secondary reporting'},
    {'id': 'mintpal-2014-july', 'url': 'https://www.coindesk.com/markets/2014/07/14/8-million-vericoin-hack-prompts-hard-fork-to-recover-funds',
     'period': 2014, 'source_type': 'contemporaneous technical reporting'},
    {'id': 'poloniex-2014-march', 'url': 'https://bitcointalk.org/index.php?topic=499580.0',
     'period': 2014, 'source_type': 'exchange forum disclosure; source format may be unavailable'},
    {'id': 'cryptsy-2014-july-disclosure', 'url': 'https://web.archive.org/web/20160325013714/http://blog.cryptsy.com/',
     'period': 2014, 'source_type': 'retrospective exchange disclosure; not contemporaneous'},
    {'id': 'bitstamp-2015-january', 'url': 'https://blog.bitstamp.net/post/bitstamp-is-open-for-business-better-than-ever',
     'period': 2015, 'source_type': 'first-party incident/update statement'},
    {'id': 'bitstamp-2015-january-independent', 'url': 'https://arstechnica.com/information-technology/2015/01/bitcoin-exchange-bitstamp-claims-hack-siphoned-up-to-5-2-million',
     'period': 2015, 'source_type': 'contemporaneous independent technical report'},
    {'id': '796-2015-january', 'url': 'https://ct.com/news/chinese-exchange-suffers-1000-btc-loss-in-uncertain-service-compromise',
     'period': 2015, 'source_type': 'contemporaneous independent reporting'},
]


def prepare():
    rows = []
    for item in PUBLIC:
        if item['url'].split(':', 1)[0] != 'https':
            raise Blocked('early_history_non_https')
        observation = sources.fetch_one((item['url'], []))
        rows.append({**item, 'fetch': observation})
    ledger = {'schema': 1, 'candidates': rows,
        'claim_scope': 'Source discovery only. No event, mechanism, loss, date attribution or incident identity is validated by this fetch ledger.',
        'private_archive_uploaded': False, 'archive_modified': False,
        'source_limit': 'Public publisher text is retained separately with raw response and normalized text digests where supported.'}
    raw = encoded(ledger)
    put(BASE / 'source-ledger.json', raw)
    retained = [row for row in rows if row['fetch']['status'] == 'retained']
    packet_paths = ['research/advanced-program/history/early-sources/source-ledger.json']
    for row in retained:
        packet_paths.append(row['fetch']['text']['path'])
        packet_paths.append('research/advanced-program/primary/' + row['fetch']['id'] + '.json')
    packet = save('adv-history-early-attribution', 'openai',
        'ROLE: historical defensive source attribution analyst. Review only exact retained public source texts '
        'attached and the explicitly enumerated 2011-2015 candidate ledger. Do not investigate/fill missing links '
        'or follow the archive. Keep each exchange/wallet incident distinct; same exchange repeated years are '
        'not one event. For each retained source, report only supported incident date, environment/protocol, '
        'confirmed failure mechanism or explicitly unknown, failed guarantee, documented response versus durable '
        'fix, high-level defensive requirement, attribution class (first-party/primary, technical report, secondary), '
        'exact verbatim quote<=300 chars, evidence-relative filename and line, limitations and confidence basis. '
        'Do not include operational steps, wallet addresses or attack sequences. Exclude source snippets below '
        'extraction limits; unavailable/future/live links remain unresolved. Distinguish report date, event date, '
        'publication date, discovered date, disclosed date and reorganization/compensation outcomes. A later '
        'indictment or retrospective does not promote uncorroborated causal claims to verified fact. Output proposed '
        'records plus explicit rejected/unsupported candidates and exact reason. This is a proposal only: no '
        'activation, comprehensive history, incident truth or source review inferred. JSON only; maximum2200 words.',
        packet_paths, {'candidate_count': len(PUBLIC), 'retained_count': len(retained),
                       'source_hashes_are_observed': True, 'knowledge_activation': 'forbidden_by_this_assignment'})
    return {'assignment': packet, 'requested': len(PUBLIC), 'retained': len(retained),
            'unavailable': [row['id'] for row in rows if row['fetch']['status'] != 'retained']}


if __name__ == '__main__':
    print(json.dumps(prepare()))
