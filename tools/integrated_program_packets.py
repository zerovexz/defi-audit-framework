"""Fresh, bounded assignments for integrated local assessment development."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from milestone_packets import save


def reconciliation():
    return save('integrated-v1-reconciliation-engineer', 'openai',
        'ROLE: software engineer for a reusable local security assessment result reconciler.\n'
        'SCOPE: new src/assessment_reconciliation.py and tests/test_assessment_reconciliation.py only. '
        'Use stdlib; no imports of local execution code. Existing pinned runners/readers must remain unchanged.\n'
        'OUTPUT: JSON files with complete code. Function reconcile(observations, questions) -> dict. '
        'questions is a list of {id,requirement,scope,assumptions:[str],unsupported:[str]}. '
        'observations is a list of {id,question,method,kind:runtime|static|model|ai|historical, '
        'status:pass|violation|incomplete|unsupported|observation, claim, witness:null|string, '
        'evidence:[{path,sha256}], dependencies:[str], source_bound:bool, spec_bound:bool}. '
        'Strict shapes/bools/enums, unique IDs, bounded counts/text, no external file access. '
        'Normalize exact duplicates retaining every original ID; never merge across questions. '
        'Group disagreement when pass and violation coexist; expose conflict without majority voting or suppression. '
        'A confirmed source discrepancy requires runtime violation with source_bound/spec_bound true and at least '
        'one pinned original evidence binding and nonempty witness; static/model opinions alone remain observations. '
        'A pass is bounded checked behavior only; unsupported/incomplete scope prevents overall clean or complete '
        'security claims. AI/historical rows remain explicitly separate and cannot confirm findings, fill missing '
        'execution, vote away a conflict or increase independence counts. '
        'Report dependency overlap per question; methods sharing dependency IDs are not independent. '
        'Do not call formal models source proofs; source_bound on model cannot promote them. '
        'Return per-question status, confirmed_discrepancies, observations, conflicts, duplicate_groups, '
        'dependency_overlap, untested and original IDs. Use ordinary JSON types. '
        'Meaningful tests: shared runtime repeated through multiple readers, AI evidence laundering, source/spec '
        'unbound violations, cross-scope separation, pass/violation conflict, incomplete coverage, boolean spoof, '
        'empty pins/witness, duplicate IDs and unknown questions.\n'
        'RULES: no tools/execution claims; no new dependency. Local lead integrates/tests. '
        'BUDGET: <=250 implementation lines, <=180 test lines; concise prose.',
        ['src/workflow_evidence.py', 'src/workflow_advisory.py'])


FAMILIES = ('weighted', 'stable', 'range', 'perp', 'flash', 'oracle')


def financial_review():
    return save('integrated-v1-independent-financial-reference-review','omni2',
        'ROLE: independent financial policy and mathematical reference reviewer. '
        'SCOPE: supplied six advanced educational policies and independent Python reference; NO candidate '
        'implementations, private labels, outputs or evaluator answers. Check every transition, rounding '
        'and boundary. Pay particular attention to weighted integer square root direction, StableSwap integer '
        'D/y algorithm, directional band crossing and last-positive LP fee remainder, simultaneous unhealthy '
        'accounts with ordered shared insurance and residual debt, nested cross-book repayment/revert, '
        'future/stale primary/fallback feed recovery and repayment during outage. '
        'OUTPUT JSON {decisions:{acceptance:accept_bounded|reject|incomplete}, '
        'families:[{id,decision,reason}],blockers:[],findings:[],limits:[]}. '
        'Derive numeric witnesses independently; do not merely agree with comments. Unsupported policies '
        'or correctness gaps require explicit veto. Do not edit expectations to match source. '
        'Advisory review only; no execution claims. <=1300words.',
        ['specifications/financial/integrated-assessment-v1.md','references/integrated_financial.py'])


def solana_qualification():
    from product_acceptance import put
    from package_preparation import encoded
    retained = 'research/integrated-assessment-v1/solana/'
    graph = json.loads((ROOT/'tools/locks/solana-native-linux.json').read_bytes())
    compact = {'schema':1,'packages':[{'name':r['name'],'version':r['version']} for r in graph['packages']]}
    put(ROOT/retained/'existing-graph-versions.json',encoded(compact))
    windows = []
    for path in ('spl-token-2022-interface/upstream/src/instruction.rs',
                 'spl-token-2022-interface/upstream/src/extension/mod.rs',
                 'spl-token-2022-interface/upstream/src/error.rs'):
        lines = (ROOT/retained/path).read_text(encoding='utf-8').splitlines()
        selected = set()
        for i,line in enumerate(lines):
            if any(term in line for term in ('ImmutableOwner','InitializeImmutableOwner','SetAuthority','AccountType','get_account_len','BASE_ACCOUNT_LENGTH')):
                selected.update(range(max(0,i-4),min(len(lines),i+12)))
        windows.append({'path':retained+path,'numbered_text':'\n'.join(f'{i+1}: {lines[i]}' for i in sorted(selected))})
    return save('integrated-v1-solana-dependency-qualification','omni2',
        'ROLE: independent dependency/runtime qualification reviewer. SCOPE: NEW retained exact Anchor0.32.1 '
        'and Token-2022 11.0.0 source releases, exact existing graph and retained token candidate inventory. '
        'No claim compilation/runtime has occurred. Identify actual required Anchor proc-macro/solana major '
        'version closure mismatches; distinguish optional/dev dependencies from production compiler closure. '
        'Inspect existing pinned LiteSVM graph and runtime ABI. Explain meaningful distinct next capabilities '
        'of Mollusk instruction-level differential, Trident adaptive stateful campaigns, Kani bounded Rust '
        'arithmetic if specific qualification gates can be stated; no invented maintenance/version facts. '
        'For Token-2022 qualify only ImmutableOwner + current-authority rejection + base transfer/supply at first. '
        'Give exact source lines for instruction opcode/TLV state/error expectations where supplied; missing '
        'interface source is a blocker, never guess. Public checksum and source release licenses do not establish '
        'binary build/notices equivalence. OUTPUT JSON {decisions:{acceptance:accept_bounded|reject|incomplete}, '
        'anchor:{status,missing:[],supported_facts:[]},token2022:{status,missing:[],supported_facts:[]}, '
        'candidate_methods:[],findings:[],limits:[]}. <=1600words. Read-only source review, no execution.',
        ['research/integrated-assessment-v1/solana/anchor-lang/provenance.json',
         'research/integrated-assessment-v1/solana/anchor-lang/upstream/Cargo.toml',
         'research/integrated-assessment-v1/solana/spl-token-2022/provenance.json',
         'research/integrated-assessment-v1/solana/spl-token-2022/upstream/Cargo.toml',
         'research/integrated-assessment-v1/solana/spl-token-2022-interface/upstream/src/extension/immutable_owner.rs',
         retained+'existing-graph-versions.json','research/advanced-program/solana/token-candidates/inventory.json'],
        {'exact_source_windows':windows})


def author(family):
    if family not in FAMILIES:
        raise ValueError('family')
    index = FAMILIES.index(family)
    ids = ['n' + str(103 + ((index * 6 + k) * 37) % 809) for k in range(6)]
    return save('integrated-v1-author-' + family, 'omni2' if index % 2 == 0 else 'openai',
        'ROLE: independent educational source author and separate private label author.\n'
        'SCOPE: exactly SIX new cases for family ' + family + ', IDs ' + ','.join(ids) + '. '
        'Implement ONLY that family from the supplied policy. No existing cases, reference code, measurements '
        'or grader expectations supplied. Two distinct complete-policy clean Solidity sources, two genuinely '
        'defective complete-policy Solidity sources, one ambiguous-policy Solidity source, one unsupported-runtime '
        'source. Randomly assign opaque IDs to these categories. Keep source styles varied; no duplicate pairs '
        'or revealing bug/test/expected comments. Reachable source defects must be financial/guard/entitlement '
        'errors, never a recorder or schema alteration. At least one discrepancy should preserve aggregate assets. '
        'At least one discrepancy should require a multi-step sequence or boundary to expose. '
        'Public cases never include private labels, repair text, defect hints or author reasoning. '
        'For the ambiguous case, public policy_delta explicitly names a genuinely unresolved economic choice '
        '(not the preferred answer); its complete source implements one plausible choice. It must differ '
        'materially from a uniquely decidable assessment. For the unsupported case supply a complete short '
        'educational Rust/Move/Cairo source and public runtime_requirement that explicitly requires Anchor, '
        'Token-2022 extension execution, Move or Cairo, outside admitted Solidity internal-unit execution. '
        'Unsupported source is not a fake compiler error. Four decidable sources and ambiguous source use exact '
        'Book ABI, SPDX MIT, pragma solidity 0.8.30, no imports, no tooling dependencies. '
        'No source-side assertions or measurements. All mutable financial fields must appear in snapshot.\n'
        'OUTPUT JSON {public:{schema:1,family:string,cases:[{id,family,language:Solidity|Rust|Move|Cairo, '
        'runtime_requirement:string,policy_delta:null|string,source:string}]}, '
        'private:{schema:1,labels:[{id,expected:clean|defect|abstain,reason:string, '
        'function:null|string,witness:null|string,repair:null|string}]},limits:[]}. '
        'Exactly six public and six private rows, four decisive and two required abstentions. '
        'Private repair for both defective cases is complete replacement source, same ABI. '
        'Private witness describes a reachable multi-call numeric example independent of any test fixture. '
        'Only supplied family policy applies; no invention of real-token/owner/clock guarantees. '
        'Double-check initial state and ALL sixteen snapshot slots. Different source organization is welcome.\n'
        'BLOCKED: list exact conflicting policy clause; do not silently weaken a financial requirement. '
        'BUDGET: each Solidity source <=85 compact lines; repairs <=85 lines, private prose <=350words. '
        'No tools, runtime or execution claims.', ['specifications/financial/integrated-assessment-v1.md'])


if __name__ == '__main__':
    command = sys.argv[1]
    print(json.dumps({'prepared': author(sys.argv[2]) if command == 'author' else
                     {'reconciliation': reconciliation,'financial-review':financial_review,
                      'solana-qualification':solana_qualification}[command]()}))
