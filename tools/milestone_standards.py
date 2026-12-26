"""Retain primary text provenance for defensive requirements without importing executable code."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'),str(ROOT / 'src')]
from package_preparation import encoded
from product_acceptance import put

SOURCES = [
    ('owasp-logic','OWASP/owasp-scs','docs/SCSVS/controls/SCSVS-GOV-3.md'),
    ('solana-signer','solana-foundation/developer-content','content/courses/program-security/signer-auth.md'),
    ('solana-owner','solana-foundation/developer-content','content/courses/program-security/owner-checks.md')]


def fetch(url,limit):
    with urlopen(Request(url,headers={'User-Agent':'local-defensive-evidence-review'}),timeout=35) as response:
        data = response.read(limit+1)
        if len(data)>limit:
            raise ValueError('primary text bound')
        return data


def main():
    base = ROOT / 'research/milestone-standards'
    index = []
    for name,repo,path in SOURCES:
        commits = json.loads(fetch('https://api.github.com/repos/'+repo+'/commits?path='+path+'&per_page=1',65536))
        revision = commits[0]['sha']
        url = 'https://raw.githubusercontent.com/'+repo+'/'+revision+'/'+path
        raw = fetch(url,128 << 10)
        put(base / (name+'.md'),raw)
        index.append({'id':name,'repository':repo,'path':path,'revision':revision,'url':url,
            'sha256':sha256(raw).hexdigest(),'retrieved_utc':datetime.now(timezone.utc).isoformat(),
            'kind':'primary_standard' if name.startswith('owasp') else 'primary_documentation',
            'use':'Defensive requirement context only; no executed implementation or coverage credit.',
            'source_status':'current source snapshot; lesson examples are not a pinned deployed protocol'})
    put(base / 'sources.json',encoded({'schema':1,'records':index,'executable_imports':False}))
    print(json.dumps({'retained_primary_sources':len(index),'implementation_credit':0}))


if __name__ == '__main__':
    main()
