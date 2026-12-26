"""Present lossless raw transition evidence and its independent checks for final adjudication."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from milestone_packets import save


def prepare():
    prepared=json.loads((ROOT/'research/milestone-weighted/milestone-weighted-trace/preparation.json').read_bytes())
    workflow=json.loads((ROOT/prepared['workflow']['path']).read_bytes())
    report=json.loads((ROOT/'runs/exports/42daa196892d4e8282fa6bfd5dbd1af7.json').read_bytes())
    forge=next(row for row in report['artifact']['observation']['tools'] if row['tool']=='forge-package')
    return save('ms-weighted-trace-final-review','omni2',
        'Final independent review after prior source/runtime reviewer accepted bounded source and scalar results but vetoed missing raw accepted-transition state. Current SEPARATE recorder emits lossless packed full financial states and rational reconciliation bytes within original output cap; all64 unchanged scalar expectations pass. Independent Python decoder matches 16 Action operations,33 full snapshots,34 rational audits, caller/calldata/return bytes, allowance use, fee credit and conservative optimal output in both directions. Traced history-loss and gross-net controls retain23 and45 scalar violations, with30 and42 independent raw-state differences respectively. Inspect actual raw Forge logs and complete source/typed plan/workflow/manifest, reference and grader. Confirm earlier raw-reconciliation gap closed or identify a concrete remaining gate blocker. Keep old insufficient recorder/review and original failed job unchanged. Runtime/initcode-size warnings apply to local test Recorder, not production deployability assurance; accept only finite local execution. Scale600 divisibility is explicit unsupported-domain rejection, never truncation. Author proposal receipt remains incomplete after provider error; judge concrete reviewed source and original local evidence rather than marking that author receipt completed. Return complete valid JSON only with top-level acceptance and decisions["lp-entry-exit-fee-ledger"].acceptance each accept_bounded/reject/incomplete, plus findings/limits and whether raw gap closed. No new execution claim or production assurance. Keep response under1600 words.',
        ['assessments/milestone-weighted-trace/contracts/Asset.sol',
         'assessments/milestone-weighted-trace/contracts/Pool.sol',
         'assessments/milestone-weighted-trace/contracts/Recorder.sol',
         'assessments/milestone-weighted-trace/assessment.json',
         'assessments/milestone-weighted-trace/recording-schema.json',
         'references/lp_entry_exit_fee_ledger.py','specifications/financial/lp-entry-exit-fee-ledger.md',
         'src/weighted_transition_evidence.py','src/ethereum_hash.py','src/package_evidence.py',
         'src/verification.py','specifications/assurance/milestone-weighted-trace.json',
         'specifications/workflows/milestone-weighted-trace.json',
         'research/milestone-weighted/trace-independent-grade.json',
         'research/milestone-weighted/opposed-controls.json',
         'tests/test_weighted_transition_evidence.py',
         'research/omni-resumed/responses/ms-weighted-reference-review.txt'],
        evidence={'raw_forge_tool':forge,'original_artifact_binding':{
            key:report[key] for key in ('id','status','artifact_verified','evidence_hash')},
            'scope':{key:report['scope'][key] for key in ('type','project','source','manifest_sha256','compiler','language','build','review','approved_inputs')},
            'input_sha256':report['artifact']['input_sha256'],
            'compilation':report['artifact']['observation']['tools'][0],
            'opposed_raw_grades':{name:{'status':grade['status'],'transitions':grade['transitions'],
                'differences':[{'step':row['step'],'field':row['field']} for row in grade['differences']]}
                for name in ('history','gross')
                for grade in [json.loads((ROOT/f'research/milestone-weighted/trace-{name}-grade.json').read_bytes())]},
            'same_frozen_reference':sha256((ROOT/'references/lp_entry_exit_fee_ledger.py').read_bytes()).hexdigest()})


if __name__=='__main__':
    print(json.dumps({'prepared':prepare()}))
