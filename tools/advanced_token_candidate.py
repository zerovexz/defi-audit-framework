"""Retain public token ABI sources and stage one explicit, unqualified ELF experiment."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tarfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding, reviewed
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put

BASE = 'research/advanced-program/solana/token-base-v4/'


def sources():
    metadata_url = 'https://crates.io/api/v1/crates/spl-token/3.5.0'
    archive_url = 'https://static.crates.io/crates/spl-token/spl-token-3.5.0.crate'
    def fetch(url, limit):
        request = Request(url, headers={'User-Agent': 'local-defi-qualification/1.0'})
        with urlopen(request, timeout=45) as response:
            raw = response.read(limit + 1)
            if len(raw) > limit:
                raise Blocked('token_public_source_limit')
            return raw
    metadata_path = ROOT / BASE / 'release-metadata.json'
    metadata_raw = metadata_path.read_bytes() if metadata_path.exists() else fetch(metadata_url, 131072)
    metadata = json.loads(metadata_raw)
    version = metadata['version']
    if version['num'] != '3.5.0' or version['crate'] != 'spl-token':
        raise Blocked('token_public_version_mismatch')
    archive_path = ROOT / BASE / 'spl-token-3.5.0.crate'
    archive_raw = archive_path.read_bytes() if archive_path.exists() else fetch(archive_url, 2 * 1024 * 1024)
    if sha256(archive_raw).hexdigest() != version['checksum']:
        raise Blocked('token_public_archive_checksum_mismatch')
    put(metadata_path, metadata_raw)
    put(archive_path, archive_raw)
    retained = []
    with tarfile.open(fileobj=io.BytesIO(archive_raw)) as archive:
        for name in ('Cargo.toml', 'Cargo.toml.orig', '.cargo_vcs_info.json',
                     'src/lib.rs', 'src/instruction.rs', 'src/state.rs', 'src/error.rs'):
            member = archive.getmember('spl-token-3.5.0/' + name)
            if not member.isfile() or member.size > 512 * 1024:
                raise Blocked('token_source_member_shape')
            raw = archive.extractfile(member).read()
            path = BASE + 'upstream/' + name
            put(ROOT / path, raw)
            retained.append(binding(path))
    value = {'schema': 1, 'status': 'public_abi_source_retained_not_binary_source_equivalence',
        'metadata': {'url': metadata_url, **binding(BASE + 'release-metadata.json')},
        'archive': {'url': archive_url, **binding(BASE + 'spl-token-3.5.0.crate')},
        'files': retained, 'upstream_declared_license': version['license'],
        'candidate_binary': binding('research/advanced-program/solana/token-candidates/spl_token-3.5.0.so'),
        'limits': ['Archive checksum matches the public crates.io release metadata; neither is independent execution evidence.',
            'Bundled ELF-to-source/build mapping, binary-specific notices and redistribution qualification remain open.',
            'Sources supply ABI/layout provenance for an isolated candidate experiment only; no installed dependency or compatibility promotion.']}
    put(ROOT / BASE / 'sources.json', encoded(value))
    return {'status': value['status'], 'retained_files': len(retained), 'crate_sha256': version['checksum']}


def packet():
    reviewed('adv-solana-token-framework-qualification')
    paths = [BASE + 'sources.json', BASE + 'upstream/src/instruction.rs', BASE + 'upstream/src/state.rs',
        BASE + 'upstream/src/error.rs', BASE + 'upstream/src/lib.rs',
        'fixtures/advanced-sbf-cpi/harness.rs', 'fixtures/solana-native/Cargo.toml',
        'specifications/financial/advanced-token-candidate.md']
    return save('adv-token-base-observer-author-v4', 'openai',
        'ROLE: independent Rust input-only runtime observer engineer.\n'
        'SCOPE: only fixtures/advanced-token-base/harness.rs, existing LiteSVM dependency graph, '
        'explicit retained SPL Token3.5.0 candidate ELF. Source/build/notices equivalence remains open; '
        'this is candidate characterization without general compatibility promotion.\n'
        'SOURCES: exact release instruction/state/error/library source, existing working observer/API, '
        'data-only execution policy. No expected results, grader or defect labels supplied.\n'
        'OUTPUT: JSON {files:[{path:"fixtures/advanced-token-base/harness.rs",content:"complete Rust source"}],'
        'limits:[],missing:[]}. Implement exactly the supplied JSON interface with full raw account '
        'snapshots before, after simulation and after send, including absent accounts. Reuse only '
        'existing dependencies in Cargo.toml. Explicitly load provided ELF using add_program under '
        'the Tokenkeg address decoded from supplied base58 (provide small local base58 decoder or '
        'use Address::from_str if API supports it; do not guess crate features). No with_spl_programs '
        'or implicit token defaults. No expected-state comparisons, hidden source-equivalent token '
        'logic, new Cargo deps or filesystem access beyond the three input paths. Return actual '
        'simulation/send fee, exact error kind/code/index, compute units and logs. Preserve full '
        'instruction account metadata and signatures from input. Every scenario starts a fresh SVM, '
        'then executes all transactions in the same VM, expiring blockhash between transactions '
        'to avoid duplicate identity when needed. No injected token-account initial bytes: all '
        'mint/account token data start zeroed; initialization occurs through loaded program '
        'instructions. Setup lamports and raw account byte lengths are explicit permitted inputs.\n'
        'RULES: Do not guess unsupported APIs. No tools/execution. Quote source for ABI assumptions.\n'
        'BLOCKED: return exact missing declarations.\nBUDGET: complete observer <=180 Rust lines, <=150 prose words.', paths)


def loader_packet():
    archive_path = 'tools/downloads/local-svm/litesvm-0.15.2.crate'
    if binding(archive_path)['sha256'] != 'f959134a3232f13a9c38786c49aa0778cb96b5b8559b8429aaef5cc5415f4d18':
        raise Blocked('token_litesvm_archive_changed')
    with tarfile.open(ROOT / archive_path) as archive:
        raw = archive.extractfile('litesvm-0.15.2/src/lib.rs').read()
    full = BASE + 'upstream/litesvm-lib.rs'
    put(ROOT / full, raw)
    lines = raw.decode().splitlines()
    excerpts = []
    for start, end in ((948, 960), (1158, 1180), (1755, 1764)):
        excerpts.extend(f'{index}: {lines[index-1]}' for index in range(start, end + 1))
    path = BASE + 'upstream/litesvm-loader-blockhash-api.txt'
    put(ROOT / path, ('\n'.join(excerpts) + '\n').encode())
    original = json.loads((ROOT / 'research/omni-resumed/packets/adv-token-base-observer-author-v4.json').read_bytes())
    return save('adv-token-base-observer-loader-v4b', 'omni2', original['task'] +
        '\nNEW MATERIAL SCOPE: pinned loader/blockhash API now supplied, resolving the completed earlier '
        'missing-declaration response without retrying that id. Use explicit add_program_with_loader with '
        'BPFLoader2 id BPFLoader2111111111111111111111111111111111, matching the retained upstream loader '
        'selection for this ELF. Decode that id locally too. Call expire_blockhash before each transaction '
        'after the first, then latest_blockhash when constructing that transaction. Do not use default '
        'upgradeable loader. Complete only the same allowlisted observer file.\n',
        ['specifications/financial/advanced-token-candidate.md',
         'fixtures/advanced-sbf-cpi/harness.rs', 'fixtures/solana-native/Cargo.toml', path],
        {'pinned_litesvm_archive': binding(archive_path), 'full_upstream_source': binding(full),
         'prior_completed_missing_declaration': binding('research/omni-resumed/responses/adv-token-base-observer-author-v4.txt')})


if __name__ == '__main__':
    print(json.dumps({'sources': sources, 'packet': packet, 'loader-packet': loader_packet}[sys.argv[1]]()))
