"""Delegate substantive acceptance-consumer tests and unresolved dependency qualification."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from omni_followup_packets import save


def prepare():
    names = []
    paths = ['src/reviewed_candidates.py', 'src/package_evidence.py', 'src/workflow_evidence.py',
        'tools/omni_candidate_adjudication.py', 'research/omni-resumed/candidate-decisions.json',
        'tests/test_omni_resumed.py']
    evidence = {'checks': {'callback': [76, 64], 'basket': [93, 61], 'sustained': [64, 64]},
                'meaning': 'First number is satisfied workflow checks, second is independently reexecuted reference values; not distinct findings.',
                'runtime_control_counts': {'callback_broken': {'satisfied': 65, 'violated': 11},
                    'basket_loss': {'satisfied': 87, 'violated': 6, 'not_applicable': 1},
                    'basket_burn': {'satisfied': 62, 'violated': 31, 'not_applicable': 1}}}
    names.append(save('candidate-consumer-review', 'openai',
        'Independently review the new coverage consumer. Find any route, raw-evidence, scope, reference or review binding that can falsely promote a candidate. Supply a complete focused unittest module using actual retained artifacts plus tampered copies; no mirroring-only tests. Keep raw logs, typed measurements, separate arithmetic and AI review separate. Explicitly accept/reject the new consumer and the three bounded closures based on supplied files.',
        paths, evidence))
    paths = ['docs/RUST_NOTICE_RECONCILIATION.md', 'docs/LITESVM_DEPENDENCY_QUALIFICATION.md',
        'tools/litesvm_notice_index.py', 'research/product-cycle2/notice-followup.json',
        'research/capability-v1/rust-notice-intake.json']
    names.append(save('dependency-qualification', 'omni2',
        'Independently qualify the existing fixed LiteSVM Rust dependency evidence for local use and redistribution. Focus on the five unresolved notice texts and existing linked obligations. Do not invent license text, infer a license from unrelated paths, download code, add dependencies or repeat a general inventory. Give a concrete per-crate and distribution decision, exact missing evidence, and any current overclaim that should be corrected. No external messages.',
        paths, {}))
    return {'prepared': names}


if __name__ == '__main__':
    print(json.dumps(prepare()))
