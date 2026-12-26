"""Independent integration check for the concrete continuation-v4 additions."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding, reviewed
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put

NAME = 'adv-continuation-v4-integration'


def prepare():
    paths = ['src/package_intake.py', 'src/assessment.py', 'tools/advanced_evaluation_audit.py',
        'tools/advanced_current_validation.py', 'tools/advanced_program_report.py',
        'tools/advanced_v4_integration.py',
        'tests/test_curated_history.py', 'tests/test_package_intake.py', 'tests/test_source_portfolio_evidence.py',
        'tests/test_register_runtime_evidence.py', 'tests/test_settlement_commit_model.py',
        'tests/test_token_candidate_evidence.py',
        'research/advanced-program/gate-adjudication/current-v4.json',
        'research/advanced-program/evaluation/source-batch4/adjudicated-evaluation-v4.json',
        'research/advanced-program/requirement-register-review-v2.json',
        'research/advanced-program/solana/token-base-v4/candidate-acceptance-v4.json',
        'research/advanced-program/history/bulk/retrieval-acceptance.json']
    return save(NAME, 'omni2',
        'ROLE: independent integration and claim-boundary reviewer.\nSCOPE: completed current '
        'continuation-v4 additions. Separately accepted loader, financial graders, typed register '
        'and token candidate keep exact implementation/publication pins. Review new passive intake, '
        'current-evidence CLI opt-in, evaluation label/privacy/repair audit, regression capture and '
        'report integration. This is not another baseline inventory or complete codebase audit.\n'
        'OUTPUT: JSON {decisions:{acceptance:accept_bounded|reject|incomplete,integration:same},'
        'blockers:[],findings:[],limits:[]}. Check six independent label decisions, private labels '
        'withheld from evaluator packets, three regraded repairs, timings scoped correctly, '
        'no improvement claim with all arms6/6, no wider taxonomy promotion, original89/97 and '
        '435-record v2 publication preserved, current5 accepted/3 open overlay separate,32 '
        'supplemental source records distinguished from incidents, token candidate16 transactions '
        'is not general compatibility. Tests should expose meaningful trust/binding gaps rather '
        'than substitute for runtime evidence. Do not infer test execution from their source; '
        'full host/WSL regression is run and captured separately after this review. '
        'Check report does not imply model source equivalence or actual provider charges. '
        'Reading source and matching local digests is not authenticated execution. '
        'If accepted, local lead publishes a separate bounded integration decision then captures '
        'full regression. Do not require broader unimplemented Anchor/Move/Cairo to accept this scope.\n'
        'RULES: Do not guess. Quote exact supplied source for blockers. No execution claim.\n'
        'BLOCKED: concrete reproducible integration defect; keep other scope decisions separate.\n'
        'BUDGET:<=1100 words.', paths)


def publish():
    _, response, review = reviewed(NAME)
    if response['decisions'].get('integration') != 'accept_bounded' or response.get('blockers'):
        raise Blocked('v4_integration_review_veto')
    value = {'schema': 1, 'status': 'accepted_bounded_source_integration',
        'review': {'id': NAME, **review}, 'decisions': response['decisions'],
        'findings': response['findings'], 'limits': response['limits'],
        'validation': 'Separate captured full host/WSL validation required before reporting regression totals.',
        'historical_milestone_preserved': True, 'public_release': False}
    path = 'research/advanced-program/integration-acceptance-v4.json'
    put(ROOT / path, encoded(value))
    return {'status': value['status'], 'publication': path}


if __name__ == '__main__':
    print(json.dumps({'prepare': prepare, 'publish': publish}[sys.argv[1]]()))
