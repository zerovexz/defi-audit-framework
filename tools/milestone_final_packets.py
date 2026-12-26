"""Submit complete corrected artifacts to reviewers separate from their implementation authors."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from milestone_packets import save


def prepare():
    pin='cd48b174ac840e3a2fee50a2da79ea9c8e13590819b0fa0c8f1b5d4f66057046'
    base=f'runs/solana-native/{pin}/80684017e6ac424ba0adcbd742c2f129/'
    native=save('ms-solana-final-review','openai',
        'Fresh independent final review of the corrected educational native-SVM route. Original admission review found same-process arbitrary source could forge observations: current exact hash-pinned reviewed-source registry admits only inspected educational candidate and explicit opposed control. This is deliberately NOT general adversarial native source qualification or execution attestation. Validate corrected admission/schema/timeout retention and concrete runtime grade: 29 cases, 27 transactions+2 setup rejections, explicit no signer mutation commits and is rejected by grader. Two clean native builds produced identical binary hash d90fdeeb8869fc523ab99db550f206f263f19c9660e8d173de6a5d5285ba71bd. Pinned crate graph remains exactly same package closure as original pilot; root now adds three direct dependencies and checks root edges/features/targets. Do not reject bounded trusted reviewed-code execution merely because general hostile-code observation is unsupported. Identify any actual unclosed blocking defects for this stated boundary. Prior advisory transport receipt was incomplete and invalid JSON; its findings were manually validated, no acceptance assumed. This fresh review needs complete valid JSON with decisions.acceptance accept_bounded/reject/incomplete and exact limits. No code replacements unless a concrete defect is demonstrated, keep response under1400 words.',
        ['src/solana_native.py','src/solana_native_evidence.py','tools/solana_native_assurance.py',
         'tools/solana_native_stage.py','tools/solana_native_worker.py','tools/run_solana_native.sh',
         'tools/build_solana_native.sh','tools/solana_native_graph.py','tools/litesvm_stage.py','tools/litesvm_preflight.py',
         'src/foundation.py','src/ingestion.py','tools/product_acceptance.py',
         'fixtures/solana-native/Cargo.toml','tools/locks/solana-native-profile.json',
         'tools/locks/solana-native-reviewed.json','assessments/solana-ledger/processor.rs',
         'assessments/solana-ledger/cases.json','assessments/solana-ledger/solana-native.json',
         'fixtures/solana-native/harness.rs','tests/test_solana_native_assurance.py',
         base+'grade.json','research/milestone-solana/review-adjudication.json'],
        evidence={'raw_receipt':json.loads((ROOT/(base+'stdout.json')).read_bytes()),
            'complete_graph':json.loads((ROOT/'tools/locks/solana-native-linux.json').read_bytes()),
            'lock_root_and_provenance':{'sha256':sha256((ROOT/'fixtures/solana-native/Cargo.lock').read_bytes()).hexdigest(),
                'root':__import__('tomllib').loads((ROOT/'fixtures/solana-native/Cargo.lock').read_text())['package'][
                    next(i for i,p in enumerate(__import__('tomllib').loads((ROOT/'fixtures/solana-native/Cargo.lock').read_text())['package']) if p['name']=='educational-solana-native')],
                'other_packages_identical_to_original':True},
            'opposed_grade':json.loads((ROOT/'runs/solana-native/3621268a7ace4660d9cd4d3f989c5234376756120af72b8e22b0300be535ee23/341656d613f04d02b0ce9b0b3374a3ba/grade.json').read_bytes()),
            'source_mutation':'Exactly remove is_instruction_account_signer(0) check; no other source/observer/case change.'})
    planning=save('ms-planning-final-review','omni2',
        'Fresh independent final review of concrete planning corrections. Earlier review correctly rejected compile-only overblocking and missing compatibility check. Current logic distinguishes compile-only, recorded_relations and legacy modes; rejects unknown capabilities and unsupported review strings; recorded_relations uses existing closed-source compatibility inspector. Nine focused controls pass including a gate-created compile-only scope with no Forge. Review code and substantive remaining discrepancies; no execution claims. Return decisions.acceptance accept_bounded/reject/incomplete, concise exact reasoning and limits. Do not require property specifications for intentional compile-only operation or infer dependency presence is runtime assurance.',
        ['src/assessment_plan.py','src/engine_results.py','src/package_compatibility.py','src/package_gate.py',
         'src/relations.py','src/workflow_plan.py','src/workflow_runtime.py','tests/test_milestone_planning.py'])
    return [native,planning]


if __name__=='__main__':
    print(json.dumps({'prepared':prepare()}))
