"""Focused authorized Omni assignments for coverage, financial specification and Solana engineering."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from package_preparation import encoded
from product_acceptance import put
from omni_followup_packets import files

BASE = ROOT / 'research/milestone-solana'


def save(name, provider, task, paths=(), evidence=None):
    value = {'schema': 1, 'id': name, 'provider': provider, 'task': task, 'files': files(paths),
        'evidence': evidence or {}, 'rules': [
            'Use only supplied approved local educational sources. No tools, execution, network calls or target selection.',
            'Keep source defect, specification error, recorder discrepancy, missing measurement and unsupported generalization separate.',
            'Quote exact supplied file/line evidence; use observed/derived/inferred/assumed labels for factual research claims.',
            'Propose complete code where requested, no stubs. Do not claim execution or production assurance.',
            'Independent reviews are advisory; local lead runs and adjudicates changes.',
            'Return JSON only; bound prose to 2200 words, code may be longer.'],
        'output_schema': {'findings': [], 'decisions': {}, 'files': [{'path': 'relative path', 'content': 'complete text'}],
                          'derived_values': {}, 'missing': [], 'limits': []}}
    raw = encoded(value)
    if len(raw) > 512 << 10:
        raise ValueError('packet bound')
    put(ROOT / 'research/omni-resumed/packets' / (name + '.json'), raw)
    return name


def prepare():
    names = []
    names.append(save('ms-coverage-engine-review', 'openai',
        'Review actual engine capabilities versus the original taxonomy and current 88/97 coverage. Identify specific overclaims, redundant shared components and available-but-narrow interfaces. Produce a twenty-area gap matrix with multiple evidence flags rather than treating coverage as a single scalar. Give concrete reusable engineering priorities, and identify source lines where availability is confused with qualified integration. No new inventory counts as progress.',
        ['defi-security-taxonomy.md', 'src/engine_results.py', 'src/assessment_plan.py', 'src/workflow_runtime.py',
         'src/package_preparation.py', 'src/verification_sources.py', 'docs/DEFENSIVE_COVERAGE.md']))
    names.append(save('ms-weighted-financial-spec', 'omni2',
        'Author an independent exact Python Fraction/integer reference and reviewed financial specification for the unsupported lp-entry-exit-fee-ledger gate. Fixed two-asset 2:1 weighted AMM, ordinary assets, two LPs, proportional joins/exits, explicitly segregated fees and historical fee entitlement across changing LP weights. Need actual entry, swaps in both directions, partial exit and individual fee claims with per-asset conservation and rejected operations. Propose a small deterministic sequence and at most 64 named scalar measurements plus exact independent reference code. Derive fee entitlement without incorrectly repricing historical fees after join/exit; choose an explicit implementable rational/index or settled-checkpoint policy. Do not author Solidity implementation; another author will implement from this specification. Include clean and opposed source-control expectations; do not weaken original gate.',
        ['src/relations.py', 'specifications/assurance/phase24-scope-gaps.json',
         'assessments/director-constant-product/contracts/ConstantProductPool.sol'] if (ROOT / 'assessments/director-constant-product/contracts/ConstantProductPool.sol').is_file()
        else ['src/relations.py', 'specifications/assurance/phase24-scope-gaps.json']))
    names.append(save('ms-solana-profile-review', 'openai',
        'Review the existing exact LiteSVM build/runtime route and design a concrete minimal Solana expansion: approved educational Rust program running through SVM account privileges and atomic transaction rollback, with supplied custom source compile admission. Native builtin processor is an acceptable first separately labeled route if SBF compiler closure unavailable, but MUST never be called SBF/on-chain program equivalence. Specify exact signer/owner/writable/account-type/duplicate-alias/account-count/framing controls, original account data+lamports+fee observations, rejected-instruction rollback and simulation non-persistence. Identify smallest changes reusing already pinned dependency graph and isolation. Supply complete Rust instruction processor if exact API permits; otherwise identify precisely missing upstream API snippets. Also identify SBF/Mollusk/Trident complementary gaps without inventing runtime evidence.',
        ['fixtures/litesvm-system-transfer/Cargo.toml', 'fixtures/litesvm-system-transfer/src/main.rs',
         'tools/litesvm_stage.py', 'tools/build_litesvm.sh', 'tools/litesvm_worker.py', 'src/litesvm_evidence.py',
         'docs/LITESVM_DEPENDENCY_QUALIFICATION.md'],
        {'existing_native_builtin_api': 'LiteSVM::add_builtin(program_id: Address, entrypoint: BuiltinFunctionRegisterer); exact dependency APIs being inspected locally.'}))
    return {'prepared': names}


if __name__ == '__main__':
    print(json.dumps(prepare()))
