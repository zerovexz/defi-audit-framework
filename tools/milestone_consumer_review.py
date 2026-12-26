"""Freeze a separate review of weighted acceptance consumption and coverage wiring."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from milestone_packets import save


def prepare():
    return save('ms-weighted-consumer-review','omni2',
        'Independently review the NEW weighted LP coverage consumer, local acceptance publisher, focused regressions and coverage integration. Separate task from accepted source/six-control review. Confirm publication revalidates all seven real source runs, both final review veto levels, narrower earlier reference/clean-trace acceptances while retaining their incomplete whole-gate status, source/manifest/input/receipt/raw-log pins, unchanged recorder/assets across controls, independently reexecuted Fraction expectations, full states/rational audits and all six opposed controls. Twelve focused local tests passed; worker must not claim execution. Treat locally pinned publication and approved fixed fixture as the trust boundary, not adversarial execution attestation. Identify actual bugs that can change accepted bounded coverage or omit required evidence, distinguish generic hardening outside this closure, provide concrete minimal corrections if needed. Acceptance index is already locally published but coverage/current reports remain provisional pending this consumer review. Keep earlier complete receipts with incomplete decisions distinct from the three incomplete provider dispatches. Return JSON decisions.acceptance=accept_bounded/reject/incomplete and actionable findings with exact source quotes. No tools or execution. No production/general Solana/arbitrary rational assurance. Under1300 words.',
        ['src/weighted_lp_evidence.py','tests/test_weighted_lp_evidence.py','tools/milestone_acceptance.py',
         'tools/defensive_coverage.py','src/reviewed_candidates.py','src/package_evidence.py',
         'src/workflow_plan.py','src/verification.py','src/verification_sources.py',
         'src/weighted_transition_evidence.py','references/lp_entry_exit_fee_ledger.py',
         'research/milestone-weighted/reference-freeze.json','research/milestone-weighted/acceptance.json',
         'research/omni-resumed/responses/ms-weighted-controls-final-review.txt',
         'research/omni-resumed/responses/ms-weighted-reference-review.txt',
         'research/omni-resumed/responses/ms-weighted-trace-final-review.txt'],
        evidence={'focused_tests':{'methods':12,'passed':12,'command':'python -I -S -B -m unittest discover -s tests -p test_weighted_lp_evidence.py -v'},
            'scalar_violation_counts':{'clean':0,'history':23,'gross':45,'entry':17,'reverse':11,'rollback':16,'beneficiary':7},
            'raw_clean':{'transitions':16,'states':33,'rational_audits':34,'differences':0},
            'expected_local_obligations':{'prior_bounded':88,'proposed_bounded':89,'total':97},
            'native_gate':'Trusted host Rust source expansion is separate and does not close broad Go/Rust source admission.'})


if __name__=='__main__':print(json.dumps({'prepared':prepare()}))
