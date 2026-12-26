"""Retain publisher-digested SBF tools; downloading does not qualify or execute the compiler."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put


def download():
    release_path=ROOT/'research/advanced-program/primary/c88671b680aefbf8e40e.txt'
    release=json.loads(release_path.read_bytes())
    asset,=[row for row in release['assets'] if row['name']=='platform-tools-linux-x86_64.tar.bz2']
    if release['tag_name']!='v1.58' or asset['size']>600*1024*1024 or not asset['digest'].startswith('sha256:'):
        raise Blocked('unexpected_sbf_publisher_metadata')
    folder=ROOT/'tools/downloads/advanced-sbf';folder.mkdir(parents=True,exist_ok=True)
    path=folder/asset['name'];expected=asset['digest'][7:]
    if not path.exists():
        partial=folder/(asset['name']+'.partial')
        with urlopen(Request(asset['browser_download_url'],headers={'User-Agent':'LocalDefensiveResearch/1.0'}),timeout=55) as source,partial.open('xb') as output:
            size=0;digest=sha256()
            while data:=source.read(1024*1024):
                size+=len(data)
                if size>asset['size']:raise Blocked('sbf_asset_size_changed')
                digest.update(data);output.write(data)
        if size!=asset['size'] or digest.hexdigest()!=expected:raise Blocked('sbf_publisher_digest_mismatch')
        partial.rename(path)
    else:
        digest=sha256()
        with path.open('rb') as source:
            while data:=source.read(1024*1024):digest.update(data)
        if path.stat().st_size!=asset['size'] or digest.hexdigest()!=expected:raise Blocked('saved_sbf_asset_changed')
    result={'schema':1,'release':release['html_url'],'tag':release['tag_name'],
        'release_metadata_sha256':sha256(release_path.read_bytes()).hexdigest(),
        'asset':{'path':path.relative_to(ROOT).as_posix(),'sha256':expected,'bytes':asset['size'],'url':asset['browser_download_url']},
        'qualification':'download_only_not_executed','maintenance_observation':release['published_at'],
        'limitations':'Publisher digest from retained GitHub API metadata, no independent reproducible-build claim. License/dependency/runtime qualification still required.'}
    put(ROOT/'research/advanced-program/solana/sbf-download.json',encoded(result))
    return result


if __name__=='__main__':
    if sys.argv[1:]!=['download']:raise Blocked('expected_download')
    print(json.dumps(download()))
