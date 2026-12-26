"""Measure complementary evidence and retain candidate/runtime qualification decisions."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from advanced_acceptances import binding
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put
import settlement_commit_model

BASE=ROOT/'research/advanced-program'


def measure():
    outcomes=[settlement_commit_model.check(v) for v in ('atomic','identity-first','effects-first')]
    if outcomes[0]['status']!='verified_model' or any(r['status']!='counterexample' for r in outcomes[1:]):
        raise Blocked('commit_model_controls')
    put(BASE/'bridge/durable/commit-model.json',encoded({'schema':1,'results':outcomes,
        'source':binding('src/settlement_commit_model.py'),'source_equivalence':False}))
    records=[]
    for path in sorted((BASE/'evaluation/source-batch4').glob('adv-he4v2-k*/result.json')):
        row=json.loads(path.read_bytes())
        if row['repair']:continue
        workflow=json.loads(path.with_name('workflow.json').read_bytes())
        export=json.loads((ROOT/row['evidence']['path']).read_bytes())
        tool=next(t for t in export['artifact']['observation']['tools'] if t['tool']=='forge-package')
        from advanced_financial_evidence import logs,word
        from ethereum_hash import keccak
        topic='0x'+keccak(b'State(uint256,bool,uint256[8])').hex()
        states=[]
        for event in logs(tool):
            if event['topics']==[topic]:
                data=bytes.fromhex(event['data'].removeprefix('0x'))
                states.append([word(data,i) for i in range(2,10)])
        conservation=all(sum(s[:3])==sum(states[0][:3]) for s in states)
        records.append({'id':row['id'],'aggregate_asset_conservation':'satisfied' if conservation else 'violated',
            'per_user_reference_verdict':row['prediction'],'state_snapshots':len(states),'export':row['evidence'],
            'implementation_independence':'External author policy-only; expectations local independent policy arithmetic.',
            'executed_methods':['Forge concrete EVM','exact integer per-user reference'],
            'formal_source_equivalence':'not_established','static_findings':'not_run_in_this_portfolio'})
    value={'schema':1,'portfolio':records,'aggregate_only_source_discrepancies':sum(r['aggregate_asset_conservation']=='violated' for r in records),
        'per_user_reference_source_discrepancies':sum(r['per_user_reference_verdict']=='defect' for r in records),
        'interpretation':'Observed asset conservation alone misses all three policy/source discrepancies in this finite portfolio.',
        'independent_solver_count':0,'runtime_engine_count':1,
        'limits':['Exact policy comparison and aggregate comparison share runtime bytes; they are complementary checks, not independent runtimes.',
                  'Model controls are separate model defects, never counted as source defect detections.']}
    put(BASE/'evaluation/source-batch4/method-contributions.json',encoded(value))
    return {'model_results':[{k:r[k] for k in ('variant','status','states','transitions')} for r in outcomes],
            'aggregate_discrepancies':value['aggregate_only_source_discrepancies'],'per_user_discrepancies':value['per_user_reference_source_discrepancies']}


def token_inventory():
    archive=ROOT/'tools/downloads/local-svm/litesvm-0.15.2.crate'
    if sha256(archive.read_bytes()).hexdigest()!='f959134a3232f13a9c38786c49aa0778cb96b5b8559b8429aaef5cc5415f4d18':
        raise Blocked('litesvm_release_changed')
    files=[]
    with tarfile.open(archive) as source:
        for path in ('src/programs/mod.rs','src/programs/elf/spl_token-3.5.0.so','src/programs/elf/spl_token_2022-11.0.0.so'):
            data=source.extractfile('litesvm-0.15.2/'+path).read()
            dest=BASE/'solana/token-candidates'/Path(path).name
            put(dest,data)
            files.append(binding(dest.relative_to(ROOT).as_posix()))
    license_path='tools/downloads/local-svm/litesvm-0.15.2-LICENSE'
    if binding(license_path)['sha256']!='c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4':
        raise Blocked('litesvm_license_changed')
    put(BASE/'solana/token-candidates/LICENSE',(ROOT/license_path).read_bytes())
    files.append(binding('research/advanced-program/solana/token-candidates/LICENSE'))
    value={'schema':1,'status':'candidate_artifacts_retained_not_qualified','upstream':binding(archive.relative_to(ROOT).as_posix()),
        'artifacts':files,'new_dependency_packages':0,
        'known_boundary':'LiteSVM default-program loading selects Tokenkeg variant based on feature activation; no default-loader equivalence assumed.',
        'required_qualification':['Explicit ELF load and expected program identity, not implicit defaults.',
            'Upstream token instruction/account layout provenance, ownership, signer and authority.',
            'Mint/burn/transfer/supply conservation, account initialization/close, rejection rollback.',
            'Token-2022 extension-aware layouts and exact extension selection separate from base-token behavior.',
            'Map bundled ELF bytes to source build/version/notices; no reproducible-build or redistribution claim.'],
        'anchor_status':'Not compiled/admitted; exact anchor crates/proc macros/build graph and SBF compilation remain required.',
        'framework_candidates':{'Mollusk':'Potential instruction-focused complementary runner; needs pinned graph and distinct comparison to LiteSVM.',
            'Trident':'Potential stateful Solana sequence testing; needs pinned graph, account-generation policy and held-out controls.',
            'Kani':'Candidate bounded Rust arithmetic proof; host arithmetic is not SVM source equivalence.'}}
    put(BASE/'solana/token-candidates/inventory.json',encoded(value))
    return value


def review_packet():
    return save('adv-solana-token-framework-qualification','openai',
        'ROLE: independent Solana dependency/capability qualifier.\n'
        'SCOPE: retained bundled SPL Token3.5.0 and Token-2022 11.0.0 artifacts from pinned LiteSVM0.15.2, '
        'plus complementary Anchor/Mollusk/Trident/Kani selection. No install/execution or general support claim.\n'
        'SOURCES: exact candidate inventory, upstream loader source and license, current accepted CPI policy/source boundaries.\n'
        'OUTPUT: JSON {decisions:{acceptance:accept_bounded|reject|incomplete},candidates:[{name,status,distinct_value,'
        'next_acceptance,missing_provenance}],blockers:[],limits:[]}. Decide whether this is enough to stage '
        'specific offline tests, not whether it already verifies token compatibility. Check upstream token '
        'version/feature-selection ambiguity and binary-source-license limits. Anchor proc macros and '
        'compiler closure remain separate. Free-tools must add a distinct method, not another wrapper count.\n'
        'RULES: Do not guess missing current metadata. Quote exact supplied source; no external fetching/execution claim.\n'
        'BLOCKED: retain candidates and exact next evidence.\nBUDGET:<=650 words.',
        ['research/advanced-program/solana/token-candidates/inventory.json',
         'research/advanced-program/solana/token-candidates/mod.rs',
         'research/advanced-program/solana/token-candidates/LICENSE',
         'specifications/financial/advanced-solana-cpi.md'])


if __name__=='__main__':
    print(json.dumps({'measure':measure,'token-inventory':token_inventory,'review-packet':review_packet}[sys.argv[1]]()))
