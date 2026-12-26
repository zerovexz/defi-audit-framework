"""Send the implemented consumer correction and actual regression evidence for final review."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from omni_followup_packets import save


if __name__ == '__main__':
    paths = ['src/reviewed_candidates.py', 'tests/test_candidate_consumer_review.py',
        'research/omni-resumed/validation/index.json', 'tools/omni_candidate_adjudication.py',
        'research/omni-resumed/candidate-decisions.json', 'src/workflow_evidence.py', 'src/package_evidence.py']
    evidence = {'prior_review': json.loads((ROOT / 'research/omni-resumed/responses/candidate-consumer-review.txt').read_bytes()),
        'validation': json.loads((ROOT / 'research/omni-resumed/validation/index.json').read_bytes()),
        'lead_test_adaptations': ['Use exact retained runs/exports/<job>.json paths instead of recursively scanning every JSON in the workspace.',
                                  'Temporary copied artifacts stay under runs; original evidence is never edited.']}
    name = save('candidate-consumer-final', 'omni2',
        'Review the corrected current coverage consumer after your predecessor found the missing overall acceptance veto. The identical focused regression failed before and passed after the added condition. All 297 discovery tests now finish with 292 host passes and five default skips; all five explicit WSL controls also pass. Independently inspect current code and adapted tests, confirm whether the earlier issue is resolved, and give final accept_bounded/reject/incomplete for the exact consumer. Keep original gate limits and runtime/math/AI separation. Do not claim execution or broaden scope.',
        paths, evidence)
    print(json.dumps({'prepared': name}))
