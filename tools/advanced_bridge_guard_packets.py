"""Separate ownership for direct-book authorization recorder engineering and evidence review."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from milestone_packets import save


def engineering():
    return save('adv-bridge-direct-book-recorder', 'openai',
        'ROLE: independent Solidity measurement engineer. Own ONLY proposed complete file '
        'assessments/advanced-bridge-guards/contracts/Recorder.sol. Lead owns packaging, frozen labels, '
        'grader, execution and adjudication. Return JSON complete file objects, no execution claim. '
        'Implement input-only runtime recorder for ALL 11 book mutators in supplied Bridge.sol: '
        'SourceBook lock/deliver/finalize/activate/burn/invalidate/redeem; DestinationBook '
        'deliver/invalidate/activate/burn. Probe each from TWO direct callers: Bridge owner (Recorder) '
        'and a separate outsider forwarding contract, for22 probes. Neither caller is the immutable '
        'book coordinator. Fresh Bridge deployment for EVERY probe to prevent cross-probe contamination. '
        'Each probe must start at an otherwise VALID lifecycle state for that exact mutator; this avoids '
        'passing solely because of a status check if authorization is removed. Use receipt0, account0, '
        'amount17, lockTick0, domain11->22 and nonce1. Prefix stages:0 fresh;1 bridge.lock(0,0,17); '
        '2 additionally deliver(0,11,22,1);3 additionally advance(2),finalize(0,true); '
        '4 additionally activate(0);5 additionally burn(0). Source lock prefix0 calldata '
        'lock(0,0,17,0); deliver prefix1; finalize prefix2; activate prefix3; burn prefix4; '
        'invalidate prefix2; redeem prefix5. Destination deliver prefix1 calldata deliver(0,17); '
        'invalidate prefix2 amount17; activate prefix3 amount17; burn prefix4 amount17. '
        'Probe index ordering source methods above first, then destination methods; for each method '
        'owner first, outsider second. Always call target directly, never through Bridge forwarding. '
        'The recorder MUST contain no expected values, assertions about outcomes, frozen snapshots, '
        'labels or mutations. Its sole test is test_RecordObservations(). Emit event '
        'BookProbe(uint256 index,uint256 method,bool outsider,address bridge,address target,address actor,'
        'address coordinator,address owner,bytes input,bool committed,bytes returned) between '
        'BookState(uint256 index,bool afterOperation,uint256[] values) before/after logs from bridge.snapshot(). '
        'Emit Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d) with actual=1 '
        'if direct call commits, else0, for existing generic runtime route. Compiler0.8.30 SPDX MIT; '
        'import ./Bridge.sol; no dependencies, cheatcodes, arbitrary targets or external operations. '
        'Use typed abi.encodeCall or exact abi.encodeWithSignature; no hardcoded expected rejection reason. '
        'Use scoped locals/helper functions if stack depth is an issue with the wide event. '
        'Prefer<=160 lines; supplementary prose<=400 words.',
        ['assessments/advanced-bridge/contracts/Bridge.sol',
         'specifications/financial/advanced-bridge-recovery.md'])


def review():
    base = ROOT / 'research/advanced-program/bridge/direct-books'
    observations = {}
    for variant in ('clean', 'source-open', 'destination-open'):
        grade = json.loads((base / f'adv-bridge-guards-{variant}/full-state-grade.json').read_bytes())
        report = json.loads((ROOT / f'runs/exports/{grade["job"]}.json').read_bytes())
        observations[variant] = {'job': grade['job'], 'evidence_sha256': grade['evidence_sha256'],
            'forge': next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package'),
            'grade_summary': {key: value for key, value in grade.items() if key not in ('differences', 'results')}}
    return save('adv-bridge-direct-book-runtime-review', 'omni2',
        'ROLE: independent direct-book authorization source/runtime reviewer, not recorder engineer or '
        'local integrator. Review only this distinct extension to the accepted bridge accounting portfolio. '
        'Every one of11 book mutators is called directly by coordinator owner and outsider,22 clean probes. '
        'Fresh bridge for each probe, receipt0/account0/amount17. Complete29-field before snapshots matched '
        'independent existing reference plus handwritten stage table before execution. Exact outcome, calldata, '
        'caller roles, fresh bridge/target identities, coordinator identity, Error(coordinator) bytes and '
        '44 financial snapshots are checked. Clean rejects all22 and preserves all1276 field comparisons. '
        'Two source controls remove one book guard each: source-open commits14 source calls and preserves8 '
        'destination rejections; destination-open commits8 destination calls and preserves14 source rejections. '
        'These executions check otherwise-valid lifecycle input so rejection cannot be masked by invalid status. '
        'All three ORIGINAL Forge tool transcripts supplied; use them to distinguish direct-call outcomes '
        'from summaries. Do not interpret one book mutated alone as a full coordinated financial transition. '
        'Recorder engineering dispatch remains INCOMPLETE despite a complete recovered file. Local correction '
        'changes0-based indices to1-based and unused auxiliary operands to0; original source/proposal retained. '
        'Each outsider is fresh; local grader correctly admits11 distinct outsiders rather than assuming one '
        'global outsider. Eight adversarial grader tests passed locally; no claim you executed them. '
        'Check ABI shape/order, direct target selection, lifecycle validity, snapshot comparison, identity '
        'assumptions, frozen control expectations and inaccurate claims. Scope excludes arbitrary storage, '
        'receipt IDs, cross-process durability, finality implementation and original89/97 gate closure. '
        'Return compact JSON decisions.acceptance and decisions.direct_books accept_bounded/reject/incomplete, '
        'blockers[], limits[], missing[], exact source findings. Advisory only;<=1400 words.',
        ['specifications/financial/advanced-bridge-direct-books.md',
         'assessments/advanced-bridge/contracts/Bridge.sol',
         'assessments/advanced-bridge-guards-corrected/contracts/Recorder.sol',
         'src/advanced_bridge_guard_evidence.py', 'tools/advanced_bridge_guard_assurance.py',
         'src/advanced_financial_evidence.py', 'tests/test_advanced_bridge_guard_evidence.py'],
        {'frozen': json.loads((base / 'freeze.json').read_bytes()),
         'frozen_sha256': sha256((base / 'freeze.json').read_bytes()).hexdigest(),
         'recorder_provenance': json.loads((base / 'recorder-provenance.json').read_bytes()),
         'original_observations': observations,
         'controls': json.loads((base / 'control-results.json').read_bytes())})


if __name__ == '__main__':
    print(json.dumps({'prepared': review() if sys.argv[1:] == ['review'] else engineering()}))
