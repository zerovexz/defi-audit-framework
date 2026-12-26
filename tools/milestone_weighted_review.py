"""Keep unit correction, original failed recorder and measured opposed sources reviewable."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'),str(ROOT / 'src')]
from package_preparation import encoded
from product_acceptance import put
from milestone_packets import save
import verification

BASE = ROOT / 'research/milestone-weighted'


def typed_plans():
    output = {}
    for suffix in ('lean','history','gross'):
        name = 'milestone-weighted-'+suffix
        prepared = json.loads((BASE / name / 'preparation.json').read_bytes())
        workflow = json.loads((ROOT / prepared['workflow']['path']).read_bytes())
        original = json.loads((ROOT / workflow['assertions']['path']).read_bytes())
        revised = deepcopy(original)
        changed = []
        measurements = revised['packages']['pool']['measurements']
        for label,row in measurements.items():
            if label.endswith('-supply') or label.endswith('-shares'):
                row['unit']='lp-share'
                changed.append(label)
        for check in revised['checks']:
            check['assert']['right']['unit']=measurements[check['id']]['unit']
        verification.validate(revised,{'lp-entry-exit-fee-ledger'})
        path='specifications/assurance/'+name+'-units.json'
        put(ROOT / path,encoded(revised))
        result=json.loads((BASE / name / 'result.json').read_bytes())
        job=result['packages']['pool']['job']
        report=json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
        verdict=verification.evaluate(revised,{'pool':job},lambda _:report)
        put(BASE / name / 'typed-result.json',encoded(verdict))
        output[name]={'path':path,'sha256':sha256(encoded(revised)).hexdigest(),
            'corrected_units':changed,'values_or_expected_labels_changed':False,
            'counts':verdict['status_counts'],'job':job,'evidence_sha256':report['evidence_hash'],
            'workflow':prepared['workflow']}
    put(BASE / 'typed-plans.json',encoded(output))
    return output


def prepare():
    plans=typed_plans()
    return save('ms-weighted-source-runtime-review','omni2',
        'Independent final source/specification/measurement review of weighted LP entry/exit fee ledger. Reference is separately authored; the complete Solidity author proposal came from an assignment with an upstream error plus subsequent terminal source response, and its receipt remains INCOMPLETE. It is only untrusted proposed code. Local isolated compilation/runtime now exists: compact clean recorder satisfies 64 frozen values; lost historical entitlement violates 23, gross-reserve defect violates 45. Original oversized recorder compiled but Forge resource-limited and all64 are incomplete, retained unchanged. Compact recorder hashes full pre/post financial state (all balances/allowances) instead of emitting enormous byte arrays. Judge source and reference, not counts. Inspect exact fees+weighted quote, returns+actual token deltas, exact scale600 limits, rejections, repeat claims, state hashes, conservation and computed flags. A lead annotation correction assigns supply/shares lp-share in NEW typed plans; original generic unit plans/keys remain retained; numeric values unchanged. Compiler warns test Recorder exceeds production runtime/initcode limits; production Asset/Pool sizes are not measured by the current adapter. This is a local Forge test fixture, NOT deployable recorder/production assurance. Decide bounded acceptance separately from those limits. Return decisions with acceptance accept_bounded/reject/incomplete, explicit fatal findings or exact corrections and a gate decision lp-entry-exit-fee-ledger. Do not claim execution, deployed compliance or general rational denominator support.',
        ['specifications/financial/lp-entry-exit-fee-ledger.md','references/lp_entry_exit_fee_ledger.py',
         'assessments/milestone-weighted-lean/contracts/Asset.sol','assessments/milestone-weighted-lean/contracts/Pool.sol',
         'assessments/milestone-weighted-lean/contracts/Recorder.sol','research/milestone-weighted/reference-freeze.json',
         'research/milestone-weighted/typed-plans.json','research/milestone-weighted/opposed-controls.json',
         'research/milestone-weighted/original-recorder-failure.json','src/package_evidence.py','src/verification.py'],
        evidence={'plans':plans,'runtime_samples':{name:json.loads((ROOT / f'runs/exports/{binding["job"]}.json').read_bytes())[
            'artifact']['observation']['tools'][-1]['observations'] for name,binding in plans.items()},
            'separate_reference_review':'research/omni-resumed/responses/ms-weighted-reference-review.txt'})


if __name__=='__main__':
    print(json.dumps({'prepared':prepare()}))
