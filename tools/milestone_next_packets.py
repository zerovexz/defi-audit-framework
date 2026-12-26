"""Continue focused author/reviewer assignments with only the relevant source closure."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from milestone_packets import save


def prepare():
    spec = json.loads((ROOT / 'research/omni-resumed/responses/ms-weighted-financial-spec.txt').read_bytes())
    names = [save('ms-weighted-implementation', 'openai',
        'Implement this independently authored exact financial specification in complete self-contained Solidity 0.8.30 files: ordinary exact-transfer ERC20-like Asset, weighted 2:1 Pool, and raw Observation recorder test_RecordObservations(). No imports outside own 3-file package, no cheatcodes. Fixed Cancun/default optimizer. Preserve all 64 measurement names/order/expectations from provided reference; do not embed expected labels into recorder. Observer reads actual balances, return values and exact state. For historical fees a fixed scale=600 is acceptable ONLY with explicit checked representability checks on fee accrual, and documented unsupported rational denominators; never truncate f*scale/S. Settle checkpoints before changing LP shares. Record rejection state equality using hashes of ALL relevant state including wallets, pool custody, reserves/fees, shares/indices/checkpoints/credits/allowances as relevant. Reserve/fee conservation must be computed from actual Asset balances after EVERY transition. Final all_transitions_reconciled is computed; no constant flag. Trading optimality flags use actual pre/post amounts and exact weighted inequality. Return complete files in JSON and any contradictions with the independent spec, never change labels to fit your code. Minimal source variants (loss of old fee on join/exit, gross reserves, inverse weight) will be created by lead for opposed grading. Need candidate bytecode well under 256 KiB compiler input, <=64 Observation rows, EVM code size 24KiB. Use bounded values checked u64 to fit weighted uint256 intermediate. Keep implementation split sensibly.',
        evidence={'independent_financial_specification_and_reference': spec['files'],
                  'recording_event': 'event Observation(uint index,uint observed,uint a,uint b,uint c); emit 64 sequential indices, operands zero. Separate assertion plan contains expected results.'})]
    paths = ['assessments/solana-ledger/processor.rs','fixtures/solana-native/harness.rs',
        'research/milestone-solana/upstream/solana-program-runtime-4.1.2-invoke_context.rs',
        'research/milestone-solana/upstream/solana-transaction-context-4.1.2-instruction.rs',
        'research/milestone-solana/upstream/solana-transaction-context-4.1.2-instruction_accounts.rs']
    names.append(save('ms-solana-code-review', 'omni2',
        'Independently review this newly authored custom native-SVM ledger processor and observer against actual supplied pinned APIs. 48-byte account schema magic LEDGER01, source authority, u64 balance; 9-byte instruction version1+amount. It transfers INTERNAL ledger units, not lamports or SPL; preserve that boundary. Find substantive authorization, identity, owner, writable, alias, layout, arithmetic, transaction rollback or observation holes. Provide exact patches where demonstrated; prioritize correct admitted source execution and standards-backed controls. Does not claim full proposed predecessor design, SBF, CPI, deployment or Anchor semantics. Evaluate source and source/recipient self alias and whether outsider-controlled destination must have same authority (policy says transfer to any typed same-program destination; only debit requires source authority). Exact runtime deps and build proceeding independently. Return code replacements and key negative control expectations; no execution claims.', paths))
    return {'prepared': names}


if __name__ == '__main__':
    print(json.dumps(prepare()))
