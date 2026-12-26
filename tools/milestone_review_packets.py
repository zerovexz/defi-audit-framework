"""Freeze focused independent specification and implementation-admission review packets."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'),str(ROOT / 'src')]
from milestone_packets import save


def prepare():
    names = [save('ms-weighted-reference-review','openai',
        'Independently audit this externally authored financial specification and exact Python reference before accepting the separately authored Solidity. Verify the X^2 Y directions/rounding, historical fee entitlement, joins/exits, conservation and rejected-state semantics. Recompute the fixed sequence from stated rules, find specification mistakes or reference mistakes separately from source defects. Candidate uses integer scale 600 with EXACT divisibility checks for fee*600/supply and preserves scaled credits; general rational supply behavior explicitly unsupported. Do not mistake this deliberate narrower implementation domain for truncation. Give acceptance accept_bounded/reject/incomplete under decisions and enumerate exact numeric results and substantive gaps. No execution claim.',
        ['specifications/financial/lp-entry-exit-fee-ledger.md','references/lp_entry_exit_fee_ledger.py',
         'research/milestone-weighted/reference-freeze.json'])]
    names.append(save('ms-solana-admission-grader-review','omni2',
        'Independent review of the complete new educational Rust native-builtin SVM admission, isolated build, observer and independent grader. Check source/manifest/runtime pins, root graph checks, off-line isolation boundaries and grade counterfeit/missing/duplicate states. Verify authority/owner/layout/arithmetic semantics, fee-only rejection rollback, simulation non-persistence and multi-instruction rollback. Two executable typed account cases are REJECTED BY SETUP and deliberately earn no processor-branch coverage; do not turn them into transaction success. Original System Program remains separate. Use exact code and APIs to identify substantive holes, supply complete patches and state accept_bounded/reject/incomplete. Rust build succeeded once with earlier observer, initial runtime panicked on invalid executable seeds and was corrected to explicit setup observation; current corrected build is running. No worker execution claim. This reviewer is separate from initial processor/observer author.',
        ['src/solana_native.py','src/solana_native_evidence.py','tools/solana_native_assurance.py',
         'tools/solana_native_stage.py','tools/solana_native_worker.py','tools/build_litesvm.sh',
         'tools/run_solana_native.sh','tools/litesvm_stage.py','fixtures/solana-native/Cargo.toml',
         'fixtures/solana-native/harness.rs','assessments/solana-ledger/processor.rs',
         'assessments/solana-ledger/cases.json','assessments/solana-ledger/solana-native.json',
         'tools/locks/solana-native-profile.json','research/milestone-solana/first-runtime-failure.json']))
    names.append(save('ms-planning-correction-review','openai',
        'Independently review the planning changes after another coverage reviewer found false-ready outcomes. Four focused negative regressions were executed and failed before the correction; all five now pass. Review current readiness vs dependency-file presence vs measured result semantics, recognized/unknown capability mapping, missing property specification, language/toolchain checks and any regression for intentional compile-only scopes. Give concrete justified corrections and acceptance accept_bounded/reject/incomplete. Do not infer inventory availability is qualified correctness. No execution claims.',
        ['src/assessment_plan.py','src/engine_results.py','src/package_gate.py','src/package_compatibility.py',
         'src/workflow_plan.py','src/workflow_runtime.py','tests/test_milestone_planning.py','tests/test_phase13.py']))
    return names


if __name__ == '__main__':
    print(json.dumps({'prepared':prepare()}))
