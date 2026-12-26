"""Release provenance for separate Solana compatibility qualifications."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tarfile
import tomllib
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'),str(ROOT/'tools')]
from advanced_acceptances import binding
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put

BASE = ROOT/'research/integrated-assessment-v1/solana'
RELEASES = {'anchor-lang':'0.32.1','spl-token-2022':'11.0.0','spl-token-2022-interface':'3.0.0'}


def fetch(url, maximum):
    with urlopen(Request(url,headers={'User-Agent':'local-educational-qualification/1.0'}),timeout=45) as response:
        raw = response.read(maximum+1)
    if len(raw) > maximum:
        raise Blocked('solana_public_source_size')
    return raw


def retain(crate):
    version = RELEASES[crate]
    directory = BASE/crate
    metadata_url = f'https://crates.io/api/v1/crates/{crate}/{version}'
    metadata_file = directory/'metadata.json'
    metadata = metadata_file.read_bytes() if metadata_file.exists() else fetch(metadata_url,256*1024)
    release = json.loads(metadata)['version']
    if release['crate'] != crate or release['num'] != version:
        raise Blocked('solana_release_identity')
    archive_url = f'https://static.crates.io/crates/{crate}/{crate}-{version}.crate'
    archive_file = directory/f'{crate}-{version}.crate'
    archive = archive_file.read_bytes() if archive_file.exists() else fetch(archive_url,4*1024*1024)
    if sha256(archive).hexdigest() != release['checksum']:
        raise Blocked('solana_release_checksum')
    put(metadata_file,metadata);put(archive_file,archive)
    retained = []
    with tarfile.open(fileobj=io.BytesIO(archive)) as package:
        for member in package.getmembers():
            name = member.name.partition('/')[2]
            if (not member.isfile() or member.size > 512*1024 or not name
                    or not (name in ('Cargo.toml','Cargo.toml.orig','Cargo.lock','.cargo_vcs_info.json')
                            or name.startswith(('LICENSE','src/')))):
                continue
            parts = Path(name).parts
            if '..' in parts or Path(name).is_absolute():
                raise Blocked('solana_source_member')
            raw = package.extractfile(member).read()
            path = directory/'upstream'/name
            put(path,raw)
            retained.append(binding(path.relative_to(ROOT).as_posix()))
    config = tomllib.loads((directory/'upstream/Cargo.toml').read_text(encoding='utf-8'))
    dependencies = []
    for section in ('dependencies','build-dependencies','dev-dependencies'):
        for name,row in config.get(section,{}).items():
            dependencies.append({'name':name,'section':section,'declaration':row})
    value = {'schema':1,'crate':crate,'version':version,'metadata_url':metadata_url,'archive_url':archive_url,
        'metadata':binding(metadata_file.relative_to(ROOT).as_posix()),
        'archive':binding(archive_file.relative_to(ROOT).as_posix()),'files':retained,
        'declared_license':release['license'],'dependencies':dependencies,'features':config.get('features',{}),
        'status':'checksum_verified_public_sources_not_compiled','closure_qualified':False,
        'candidate_binary_source_linkage':False,'limits':['No arbitrary registry code executed or new dependency installed.',
            'Release metadata checksum is source provenance, not ELF/source build equivalence.']}
    put(directory/'provenance.json',encoded(value))
    return {'crate':crate,'version':version,'retained_files':len(retained),'declared_dependencies':len(dependencies)}


if __name__ == '__main__':
    print(json.dumps(retain(sys.argv[1])))
