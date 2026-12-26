"""Focused follow-up assignments with explicit ownership and immutable packet IDs."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from milestone_packets import save


def register_engineering():
    coverage = json.loads((ROOT / 'research/advanced-program/current-coverage.json').read_bytes())
    samples = []
    for item in coverage['requirements']:
        sample = {key: item[key] for key in ('id', 'requirement', 'acceptance', 'module', 'assumptions',
            'limitations', 'catalog_methods', 'available_methods', 'operational_evidence')}
        for field in ('abstract_model', 'implementation', 'other_evidence', 'benchmark_checks'):
            value = item[field]
            sample[field] = ({key: value[key] for key in ('job', 'sha256', 'support', 'tool', 'scope',
                'evidence_rule', 'property', 'status', 'limitations') if key in value}
                if isinstance(value, dict) else value)
        samples.append(sample)
    return save('adv-register-correction-engineering', 'omni2',
        'ROLE: register correction engineer. Own ONLY a proposed replacement src/requirement_register.py and '
        'tests/test_requirement_register.py, returned as complete file objects; do not modify shared files or claim execution. '
        'The first publication and completed reject review remain immutable. Implement the seven exact review corrections. '
        'Separate historical_claimed_stage from review_validated_stage; historical coverage summary dictionaries are not '
        'validated runtime artifacts. Missing trusted source/build/runtime/recorder/observations/expected/grader/positive-opposed '
        'bindings must keep stage4/5 unconfirmed, without silently inventing them. Preserve compiler_metadata, static_policy, '
        'sampled_model, bounded_exhaustive_model, deductive_result, runtime_observation, cryptographic_verification kinds. '
        'Keep typed quantitative requirements and separate specification/implementation/solver/recorder/library independence '
        'fields explicitly unconfirmed where unspecified. Wider rows default stage1: family suggestions are proposed_methods '
        'only; do not fabricate condition-specific applicability from keywords. An optional reviewed per-condition applicability '
        'mapping may establish stage2 only when environment, admitted profile and explicitly relevant adapter are provided; '
        'file presence still never establishes runtime. Preserve unknown method names and reasons. Parse the numbered20 '
        'families only within heading boundaries, reject duplicate/missing family identities or missing review questions, '
        'retain correct family references. Classify enabling techniques/assumptions/outcomes separately; temporary capital '
        'remains in scope, with authority/solvency/accounting invariants requested. API build(root,coverage) and taxonomy(root) '
        'must remain usable; published(root) should read NEW requirement-register-v2.json, preserving old publication. '
        'Add meaningful boundary and false-promotion tests with synthetic minimal inputs; do not need live tools. '
        'Keep this bounded corrected register extensible, no broad security percentages. Under1000 prose words; code can be longer.',
        ['src/requirement_register.py', 'src/engine_results.py', 'defi-security-taxonomy.md',
         'research/omni-resumed/responses/adv-register-capability-review.txt'],
        {'coverage_summary_sha256': sha256((ROOT / 'research/advanced-program/current-coverage.json').read_bytes()).hexdigest(),
         'coverage_samples_without_runtime_artifacts': samples,
         'ownership': 'Proposal only; local lead owns application, publication, validation and independent review.'})


def evaluation_quality():
    return save('adv-eval-citation-remediation-review', 'omni2',
        'ROLE: independent evidence-quality reviewer, separate from frozen-label author and evaluating agents. '
        'Review the three returned16-case evaluator responses against ONLY supplied public cases and exact context '
        'per arm. You receive no private labels. Standalone has public cases only; evidence adds exact interpretations; '
        'retrieval adds those plus retrieved records. The evidence evaluator dispatch remains INCOMPLETE despite usable '
        'content; standalone/retrieval are completed. Do not alter frozen judgments or infer runtime measurements. '
        'For each arm return16 concise rows {id,citation_resolves:boolean,citation_supports_claim:boolean, '
        'remediation_supported:boolean,unsupported_causal_inference:boolean,note:string}. Case-relative '
        'V01/policy-style references resolve to public fields; claimed heldout-public.json line ranges must actually '
        'contain the cited support in the supplied file. Do not generously repair inaccurate line references. '
        'Judge remediation as a policy-consistent principle, never as an executed repair. Do not reward extra '
        'citations unless they support the claim. State whether retrieval adds any demonstrated value over exact '
        'evidence, distinguishing correct answers from cited reasoning quality; no production effectiveness claim. '
        'Return compact JSON only, under2000 words; preserve receipt statuses. Own only review findings, no code.',
        ['research/advanced-program/evaluation/heldout-public.json',
         'research/omni-resumed/packets/adv-eval-evidence.json',
         'research/advanced-program/evaluation/retrieval-context.json',
         'research/omni-resumed/responses/adv-eval-standalone.txt',
         'research/omni-resumed/responses/adv-eval-evidence.txt',
         'research/omni-resumed/responses/adv-eval-retrieval.txt'])


def register_review():
    publication = json.loads((ROOT / 'research/advanced-program/requirement-register-v2.json').read_bytes())
    keep = {'SCOPE-04-04', 'SCOPE-14-12', 'SCOPE-16-03', 'SCOPE-17-07', 'SCOPE-20-15',
            'LOCAL-upgrade-layout', 'LOCAL-compiler-type-conformance', 'LOCAL-circuit-source-closure',
            'LOCAL-native-implementation-admission', 'LOCAL-vault-share-pricing'}
    sample = [row for row in publication['records'] if row['id'] in keep]
    return save('adv-register-v2-independent-review', 'openai',
        'ROLE: independent register-v2 acceptance reviewer, not correction engineer. The first completed review '
        'rejected parsing/promotion; its seven findings and publication remain immutable. The distinct corrected '
        'publication has338 wider conditions plus97 local obligations. All wider rows are documented stage1 '
        'because no per-condition applicability approval was supplied. Of local summaries89 retain historical '
        'claims separately from unconfirmed typed validation;8 remain stage0. This deliberately does NOT erase '
        'the preserved89/97 milestone or reclassify its receipts. Check all seven corrections and optional typed '
        'artifact promotion contracts, including malformed inputs, quantification, environment/profile relevance, '
        'Boolean versus numeric equality, source/build/runtime/recorder/measurement bindings, independent expected '
        'results, grader and positive/opposed controls. Optional review manifests are local-lead controlled trust '
        'inputs, not external attestation; digest consistency is not execution. Thirty synthetic boundary/false-'
        'promotion tests passed locally. No such optional envelope is populated in this publication; therefore '
        'there are zero new validated stage3/4/5 promotions. Do not reject the conservative register merely because '
        'the historical89 are not all requalified here. Identify any actual incorrect promotions or parser defects. '
        'Return decisions.acceptance accept_bounded/reject/incomplete, blockers[], limitations[], exact source '
        'findings. Acceptance scope is corrected extensible register, not comprehensive coverage. Under1400 words.',
        ['src/requirement_register.py', 'tests/test_requirement_register.py', 'defi-security-taxonomy.md',
         'research/advanced-program/register-correction-v2.json',
         'research/omni-resumed/responses/adv-register-capability-review.txt'],
        {'publication_sha256': sha256((ROOT / 'research/advanced-program/requirement-register-v2.json').read_bytes()).hexdigest(),
         'counts': {key: publication[key] for key in ('wider_taxonomy_requirements', 'local_records_supplied',
            'original_local_obligations', 'original_local_bounded', 'stage_counts', 'review_validated_stage_counts')},
         'selected_actual_rows': sample,
         'publication_method': 'advanced_register_publication.py verifies338/435 count and incident exclusion; '
                               'the publication contains no artifact approvals or condition-specific applicability approvals.'})


def model_review():
    runs = {'quint': '3520bc0694cb4e2aa3c150e1bac5342c',
            'circom-proof': '92c6933ecffb451ca2f77f15df112e82'}
    observations = {mode: {kind: json.loads((ROOT / f'runs/advanced-engine/{run}/{kind}.json').read_bytes())
                           for kind in ('request', 'grade', 'stdout')} for mode, run in runs.items()}
    return save('adv-model-engine-integration-review', 'openai',
        'ROLE: independent source/runtime evidence reviewer. Own only review findings. Review two new versioned '
        'engine routes, retaining original vault_runner.sh, phase26_engines.py, model_worker.py, circom_proof_worker.py '
        'and historical host graders unchanged. Quint validates initial state, domains, lifecycle/cash invariants, '
        'every legal pay/guarded-idle transition and first terminal opposed failure against the actually retained '
        'ITF bytes. Partition is still12 seeded samples, max4 transitions, no successful-run witness/exhaustiveness '
        'or liveness claim. First new run failed because expected invariant-violation stderr was wrongly rejected; '
        'that receipt remains incomplete; corrected second run observed exact expected stderr and passes host '
        'qualification. Crypto proposal is complete extracted source from an INCOMPLETE dispatch; that status '
        'stays incomplete. The integration supplies trusted field/encoding context after observed compiler bytes '
        'and exact source/symbol pins;7 controls and6 replay verifications execute. Existing src/circom_proof_evidence.py '
        'already enforces core relationships, so distinct contribution is earlier adapter-contract rejection and '
        'controlled error/measurement handling, not a new proof scheme. Separate replay shares gnark-crypto; '
        'private witness provenance, setup trust and source/binary correspondence remain limited. Thirty-four '
        'focused controls passed locally (12 Quint,18 proposal,4 real artifact/context); process doubles are not '
        'cryptographic observations. Check request source binding, jail preservation, exact profile selection, '
        'fail-closed host qualification, original witness retention, CLI access and false completion. Return compact '
        'JSON decisions.acceptance and per-profile accept_bounded/reject/incomplete, precise blockers and limits. '
        'Use supplied original observations; do not claim to execute. Under1500 words.',
        ['tools/advanced_engine_assurance.py', 'tools/vault_runner.sh', 'tools/vault_worker.py',
         'tools/advanced_model_worker.py', 'tools/advanced_quint_worker.py',
         'tools/quint_trace_validation.py', 'tools/advanced_crypto_worker.py', 'tools/circom_relationships.py',
         'research/advanced-program/engine-proposals/circom_proof_worker.py',
         'src/advanced_model_evidence.py', 'src/circom_proof_evidence.py',
         'tools/phase26_engines.py', 'tools/circom_proof_worker.py',
         'tests/test_quint_trace_validation.py', 'tests/test_circom_proof_relationships.py',
         'tests/test_advanced_crypto_binding.py', 'fixtures/engine-expansion/settlement_gate.qnt',
         'runs/advanced-engine/3520bc0694cb4e2aa3c150e1bac5342c/opposed.itf.json'],
        {'original_runtime': observations,
         'known_version_note': 'Both supplied runs use the final request-bound launcher: requested input bytes are '
                               'rechecked by sha256sum in both outer and inner invocations before staging.'})


def bridge_reference():
    return save('adv-bridge-recovery-reference', 'omni2',
        'ROLE: independent bridge financial specification/reference author. Own ONLY references/advanced_bridge.py '
        'and specifications/financial/advanced-bridge-review.md, complete file objects. You receive only the '
        'independently written local two-book policy, no Solidity candidate. Check the snapshot29-field count '
        'and accounting, then implement exact integer Reference with apply/replay, and build_reference(). '
        'build_reference returns {schema:1,scenarios:[{id,actions:[{input:{kind,args,authorized:true|false}, '
        'accepted:bool,before:[29 integers],after:[29 integers],reason:string}],initial:[29 integers]}],limitations:[]} '
        'Use at least two required scenarios, at most42 actions total. Include required invalid domain/nonce/id, '
        'early/false finality, actual pause/recovery and conditional successful finalization+activation. '
        'Expected fixtures MUST be manually authored independently of Reference.replay; local lead will compare '
        'them before freezing and running implementation. Keep code compact, at most280 lines. Expose replay '
        'taking input list returning same action rows; reject operations preserve complete state. Check policy '
        'invariants after every state. Additional mathematical note must distinguish trusted finality decisions '
        'from clock age and prefinal rollback from postfinal reorganization. No real chain/exploit operations, '
        'no execution claims. Return JSON only, under600 prose words beyond code.',
        ['specifications/financial/advanced-bridge-recovery.md'])


def bridge_implementation():
    return save('adv-bridge-recovery-implementation', 'openai',
        'ROLE: Solidity engineer independent of reference author. Own ONLY '
        'assessments/advanced-bridge/contracts/Bridge.sol, complete file object containing SourceBook, '
        'DestinationBook and Bridge coordinator, plus optional README.md. Only policy supplied, no '
        'reference/scenarios/labels. Implement precise policy and all29 snapshot fields; uint256 snapshot, '
        'no expected flags, no scenario constants. Require coordinator owner and book caller identities, '
        'atomic operations, bounded input and receipt lifecycle. SourceBook owns receipt metadata, statuses, '
        'wallets and escrow; DestinationBook owns seen/quarantine/active balances. Bridge owns clock/paused '
        'and coordinates both; all state changes through described methods. Need source/destination view '
        'access for snapshot; no arbitrary external calls, dependencies, imports, cheat codes or network. '
        'Compiler0.8.30, SPDX MIT. Keep under250 Solidity lines. No recorder, reference or tests: lead owns '
        'input-only recorder. Internal-unit educational accounting, not bridge proof/finality implementation. '
        'Return complete JSON file objects and a short note, no execution claim.',
        ['specifications/financial/advanced-bridge-recovery.md'])


def bridge_review():
    base = ROOT / 'research/advanced-program/bridge'
    frozen = json.loads((base / 'freeze.json').read_bytes())
    originals, grades = {}, []
    for alias in ('rollback', 'finality'):
        name = f'adv-bridge-{alias}-clean'
        grade = json.loads((base / name / 'full-state-grade.json').read_bytes())
        report = json.loads((ROOT / f'runs/exports/{grade["job"]}.json').read_bytes())
        originals[name] = {'job': grade['job'], 'evidence_sha256': grade['evidence_sha256'],
            'forge': next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package')}
        grades.append(grade)
    controls = json.loads((base / 'control-results.json').read_bytes())
    return save('adv-bridge-recovery-runtime-review', 'omni2',
        'ROLE: independent financial/source/runtime-evidence reviewer, distinct from policy/reference and '
        'implementation authors. Review the exact two-book educational bridge policy, handwritten reference '
        'fixtures (matched against separate replay and frozen before execution), independent Solidity candidate, '
        'input-only recorder, full-state grader and supplied original Forge measurements. Clean scenarios '
        'match42 actions,84 pre/post snapshots and42 acceptance flags. Eight prelabelled control/scenario '
        'pairings match exactly:5 discrepancies and3 unexercised-rule controls. Quarantine omission and seen '
        'reset are detected by full-state equality while all acceptance flags pass. Generic sequence checks '
        'are only explicit linear equalities/domains/continuity/rejection rollback; all these controls conserve '
        'those equalities, so semantic reference equality is separately authoritative. Check amount/nonce/domain '
        'identity, seen monotonicity, escrow/quarantine/active/burned-release backing, pause/resume and allowed '
        'exits, negative-path preservation across both books, event shape/action/actor binding and exact frozen '
        'expectations. Require current policy scope: same EVM, internal integer wallets, trusted canonical '
        'decisions and virtual clock. No real-chain proof/finality, postfinal reorganization, external asset, '
        'network liveness or process durability is established. Two-call bound means finalize/activate only '
        'after canonical+age+unpaused preconditions. Do not automatically close historical bridge-finality-rollback '
        'gate or change89/97. Direct unauthorized book mutations are guarded in source but not separately '
        'exercised in this42-action portfolio; one unauthorized coordinator lock is exercised. Six adversarial '
        'recorder controls pass locally, including a wrong recipient preserved by generic conservation. '
        'Decide JSON decisions.acceptance accept_bounded/reject/incomplete, decisions.bridge_accounting same '
        'values, blockers[], limits[], precise source/spec/recorder issues. Own advisory findings only; no '
        'execution claim. Under1700 words.',
        ['specifications/financial/advanced-bridge-recovery.md', 'specifications/financial/advanced-bridge-review.md',
         'references/advanced_bridge.py', 'assessments/advanced-bridge/contracts/Bridge.sol',
         'assessments/adv-bridge-rollback-clean/contracts/Recorder.sol',
         'assessments/adv-bridge-finality-clean/contracts/Recorder.sol',
         'src/advanced_bridge_evidence.py', 'src/sequence_properties.py', 'src/advanced_financial_evidence.py',
         'tools/advanced_bridge_assurance.py', 'tests/test_advanced_bridge_evidence.py'],
        {'frozen_reference_sha256': sha256((base / 'freeze.json').read_bytes()).hexdigest(),
         'frozen_scenarios': frozen['scenarios'], 'original_clean_observations': originals,
         'clean_grades': grades, 'control_results': controls,
         'controls_sources': {variant: (ROOT / f'assessments/adv-bridge-finality-{variant}/contracts/Bridge.sol').read_text()
                              for variant in ('quarantine', 'early', 'seen', 'unburned')}})


def stable_reference():
    return save('adv-stableswap-shock-reference', 'omni2',
        'ROLE: independent exact financial specification/reference engineer. Own only '
        'references/advanced_stableswap.py and specifications/financial/advanced-stableswap-review.md. '
        'Review the supplied polynomial/root definition for internal consistency before implementation. '
        'Provide Reference with apply/replay, exact bracketing certificates for D and swap z and build_reference() '
        'returning {schema:1,actions:[{input:{kind,args,actor:A|B|T},accepted:bool,before:[23int],after:[23int],reason,certificates:[]}], '
        'initial:[23int],expected:[{symbol,expected}],limitations:[]}. Actions<=24, sampled expectations<=60. '
        'Use integer/Fraction algebra/bisection, no float. Include all required lifecycle paths and a small '
        'nondivisible fee, both swap directions, two imbalanced entries and an LP exiting its entire own '
        'shares while total supply stays positive. Freeze independently derived outputs; do not embed '
        'expected answers in a runtime recorder. Explain strict positive root uniqueness and each accepted '
        'swap floor/ceil certificate. Avoid self-inconsistent policy: call out and precisely correct any '
        'actual mathematical issue before building. No Solidity candidate source or measurements supplied. '
        'Full JSON file objects, no execution claim;<=330 Python lines and<=600 prose words.',
        ['specifications/financial/advanced-stableswap-shocks.md'])


def stable_implementation():
    return save('adv-stableswap-shock-implementation', 'openai',
        'ROLE: Solidity implementation engineer independent of reference author. Own only '
        'assessments/advanced-stableswap/contracts/StablePool.sol. Supplied policy and ordinary Asset interface; '
        'no reference/cases/labels. Implement exact23-field snapshot, constructor/ABI, root-floor D and '
        'ceil-output-reserve pricing by bounded integer arithmetic and final exact bracket checks. '
        'Use <=128 bisection iterations or Newton with exact bracket qualification, no signed overflow. '
        'Important P(D) comparison is nonnegative lhs=D^3+4xy(Ann-1)D <= rhs=4xyAnn(x+y). For swap choose '
        'least positive z satisfying that same comparison, conservative output, input fee ceil1%, historical '
        'fee credits independent of current shares, joins floor-mint and proportional partial exits, all '
        'authorization and ordinary token transfer atomicity. Root uniqueness/domain must follow given '
        'policy; if policy mathematically inconsistent identify it explicitly, no silent weakening. '
        'Implement total23 fields from actual state/balances only, no expected flags or scenario constants '
        'beyond the specified6000 bootstrap/100 amp/participants. Add internal helpers to keep source review '
        'clear. Solidity0.8.30 SPDX MIT, no imports except ./Asset.sol. No recorder or tests; lead owns them. '
        'Complete JSON source object under280 Solidity lines; no execution claim.',
        ['specifications/financial/advanced-stableswap-shocks.md',
         'assessments/advanced-concentrated-corrected/contracts/Asset.sol'])


def stable_review():
    base = ROOT / 'research/advanced-program/stableswap'
    clean = json.loads((base / 'adv-stable-clean/full-state-grade.json').read_bytes())
    report = json.loads((ROOT / f'runs/exports/{clean["job"]}.json').read_bytes())
    controls = json.loads((base / 'control-results.json').read_bytes())
    return save('adv-stableswap-shock-runtime-review', 'omni2',
        'ROLE: independent mathematical/source/runtime reviewer, not reference author or local implementation '
        'author. Review fixed two-asset stable policy with A100/Ann200, exact floor D and conservative ceil '
        'output reserve, imbalanced deposits, share minting, partial/full-personal exits and historical LP '
        'fees. Reference assignment completed; separate implementation assignment FAILED upstream and has no '
        'usable complete file, so local lead implemented from policy after receiving reference. This reduces '
        'implementation-author independence; do not invent independent authorship. Exact19-action/57-scalar '
        'reference and56 root certificates froze before execution. Host independently checks residual '
        'polynomial signs and quadratic-isqrt swap root versus reference bisection. Candidate matches19 '
        'actions/39 snapshots (23 fields), all57 scalar assertions. Five required source controls all '
        'mismatch unchanged references. Historical fee-reallocation control passes all57 scalar samples; '
        'complete state detects it. Output-rounding control is rejected by candidate invariant-decrease '
        'guard at first swap; do not claim it commits an undercollateralized swap. Gross reserve control '
        'violates generic custody; other controls can conserve generic equalities. Certificates belong to '
        'mathematics; runtime state and exact calldata/actor/snapshot logs are separate. Review arithmetic '
        'domain, polynomial uniqueness, swap sign predicate (not global monotonicity), bracket certificates '
        'and convergence, rounding, fees/old entitlement/zero-share LP claims, authorization/transfer '
        'rollback, scalar completeness and product integration. Full closure, allowance mapping observations, '
        'amplification ramps/rates, unusual assets, production Curve equivalence/economic robustness remain '
        'outside policy. No original gate closure,89/97 unchanged. Six new grader/certificate controls pass '
        'locally. Return compact JSON decisions.acceptance and decisions.stableswap_shocks '
        'accept_bounded/reject/incomplete, blockers[], limits[], precise corrections. No tools/execution '
        'claim;<=1600 words.',
        ['specifications/financial/advanced-stableswap-shocks.md', 'specifications/financial/advanced-stableswap-review.md',
         'references/advanced_stableswap.py', 'assessments/advanced-stableswap/contracts/StablePool.sol',
         'assessments/adv-stable-clean/contracts/Asset.sol', 'assessments/adv-stable-clean/contracts/Recorder.sol',
         'src/advanced_stableswap_evidence.py', 'src/advanced_financial_evidence.py', 'src/sequence_properties.py',
         'tools/advanced_stable_assurance.py', 'tests/test_advanced_stableswap_evidence.py'],
        {'frozen': json.loads((base / 'freeze.json').read_bytes()),
         'frozen_sha256': sha256((base / 'freeze.json').read_bytes()).hexdigest(), 'clean_grade': clean,
         'original_forge': next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'forge-package'),
         'controls': controls, 'control_source_transformations': 'Exact replacements in advanced_stable_assurance.candidate',
         'implementation_dispatch': 'adv-stableswap-shock-implementation remains incomplete, upstream_error; no retry/key fallback.'})


if __name__ == '__main__':
    actions = {'register-engineering': register_engineering, 'evaluation-quality': evaluation_quality,
               'register-review': register_review, 'model-review': model_review,
               'bridge-reference': bridge_reference, 'bridge-implementation': bridge_implementation,
               'bridge-review': bridge_review, 'stable-reference': stable_reference,
               'stable-implementation': stable_implementation, 'stable-review': stable_review}
    print(json.dumps({'prepared': actions[sys.argv[1]]()}))
