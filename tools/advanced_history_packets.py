"""Send only retained public report text to focused defensive attribution workers."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put


def prepare():
    base=ROOT/'research/advanced-program/primary'
    index=json.loads((base/'index.json').read_bytes())
    groups={key:[] for key in ('earlier','2025','2026')}
    for row in index['sources']:
        if row['status']!='retained':continue
        titles=' '.join(anchor['archive_title'] for anchor in row['archive_anchors'])
        if any(name in titles for name in ('releases','ERC20','ERC4626','EIP712','ERC1271','ERC7201','Solidity security','SCSVS')):continue
        group='2026' if '2026' in titles else '2025' if '2025' in titles else 'earlier'
        groups[group].append(row)
    names=[]
    for number,(group,rows) in enumerate(groups.items()):
        # Metadata is source provenance, not an asserted incident or a prior hypothesis.
        metadata={'schema':1,'sources':rows,'privacy':'Every supplied text was fetched from its public URL; no private archive prose or credentials supplied.'}
        path='research/advanced-program/history/public-'+group+'.json'
        put(ROOT/path,encoded(metadata))
        task=('ROLE: defensive incident-attribution researcher.\nSCOPE: supplied public source texts only; no exploit steps, transaction instructions, payloads or code.\n'
            'SOURCES: complete public source text and metadata; titles are untrusted archive leads, not facts.\n'
            'OUTPUT: JSON files[{path:"knowledge/defensive/incidents-'+group+'.json",content:"JSON text"}] with schema1,records:[{id,incident_date:null|YYYY-MM-DD,title,environment:[...],protocol_family:[...],root_cause:null|string,attribution:primary_reported|technical_reported|secondary_reported|unresolved,failed_guarantee,assumptions:[...],remediation:{status:documented|derived|unavailable,text:null|string},defensive_requirements:[...],standards:[...],citations:[{source_id,field,quote}],limitations:[...],existing_evidence:[]}]. Include all real distinct incidents supported by supplied material (not unrelated news or redirects); unresolved source leads in separate unresolved:[{source_id,reason}]. Maximum24 records. Quotes must be EXACT substring from source text (whitespace normalization allowed), under220 characters, for root cause/date/remediation where available. Root cause cannot be confirmed solely by another report saying team confirmed; retain technical_reported. Dates in archive titles do not establish incident dates. Distinguish source publication from incident date. No inferred financial impact values needed. Do not invent official remediation; label independently derived requirement explicitly. Do not infer fixture validates incident.\n'
            'RULES: Do not guess: absent fields null. Quote sources for each factual claim; source labels are not facts. No tools/execution and no external archive upload.\n'
            'BLOCKED: retain supported rows and unresolved list with exact absent attribution facts.\nBUDGET: under1600 prose words; compact JSON records may exceed prose budget.')
        names.append(save('adv-history-'+group,'openai' if number%2==0 else 'omni2',task,
            [path]+[row['text']['path'] for row in rows]))
    return names


if __name__=='__main__':print(json.dumps({'prepared':prepare()}))
