"""Prepare independent source/runtime reviews after original measurements exist."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from product_acceptance import put
from package_preparation import encoded
from milestone_packets import save

BASE=ROOT/'research/advanced-program'


def financial_summary():
    names=['advanced-concentrated-'+x for x in ('corrected','stale','boundary','rounding','gross','beneficiary')]
    names+=['advanced-cohort-'+x for x in ('funding-withdrawal','partial-insurance','positive-realization')]
    controls=json.loads((BASE/'financial/cohort-control-expectations.json').read_bytes())['cases']
    names.extend(row['name'] for row in controls);rows=[]
    labels={row['name']:row['expected'] for row in controls}
    for name in names:
        directory=BASE/'financial'/name;result=json.loads((directory/'result.json').read_bytes());grade=json.loads((directory/'full-state-grade-v2.json').read_bytes())
        row={'name':name,'job':grade['job'],'evidence_sha256':grade['evidence_sha256'],
            'scalar_counts':result['analysis']['status_counts'],'full_state':grade['status'],
            'transitions':grade['transitions'],'snapshots':grade['state_snapshots'],
            'difference_count':len(grade['differences']),'sequence_properties':grade['sequence_properties']['status'],
            'grade':{'path':(directory/'full-state-grade-v2.json').relative_to(ROOT).as_posix(),
                'sha256':sha256((directory/'full-state-grade-v2.json').read_bytes()).hexdigest()}}
        if name in labels:row.update(frozen_control=labels[name],label_matches=labels[name]==grade['status'])
        rows.append(row)
    value={'schema':1,'runtime':rows,'independent_review':'pending','original_gate_closure':'not_asserted',
        'distinct_contribution':'Complete 22-field range comparison detects stale active liquidity missed by all 56 scalar samples.',
        'cohort_controls':{'pairings':len(controls),'label_matches':sum(row.get('label_matches') is True for row in rows),
            'detected':sum(row.get('frozen_control')=='mismatch' and row['full_state']=='mismatch' for row in rows),
            'unexercised':sum(row.get('frozen_control')=='verified' for row in rows)},
        'classification':'Development source controls, not a production attack-detection benchmark.'}
    put(BASE/'financial/runtime-summary.json',encoded(value));return value


def forge(name):
    result=json.loads((BASE/'financial'/name/'result.json').read_bytes());job=result['packages']['pool']['job']
    report=json.loads((ROOT/f'runs/exports/{job}.json').read_bytes())
    return {'job':job,'evidence_sha256':report['evidence_hash'],
        'forge':next(row for row in report['artifact']['observation']['tools'] if row['tool']=='forge-package')}


def prepare():
    summary=financial_summary();names=[]
    paths=['src/native_package.py','tools/native_package_entry.py','tools/native_package_runner.sh','tools/native_package_stage.py',
        'tools/advanced_native_assurance.py','tools/advanced_go_headers.py','research/advanced-program/native/approved.json',
        'research/advanced-program/native/go-headers.json','assessments/advanced-native-rust/src/main.rs',
        'assessments/advanced-native-rust/src/ledger.rs','assessments/advanced-native-go/main.go',
        'assessments/advanced-native-go/ledger/ledger.go','assessments/advanced-sbf-ledger/src/lib.rs','fixtures/advanced-sbf/harness.rs',
        'tools/sbf_compile_entry.py','tools/sbf_source_stage.py','tools/build_advanced_sbf.sh','tools/build_advanced_sbf_host.sh',
        'tools/advanced_sbf_host_stage.py','tools/advanced_sbf_assurance.py','tools/advanced_sbf_worker.py','tools/run_advanced_sbf.sh',
        'src/sbf_evidence.py','research/advanced-program/solana/sbf-approval.json','research/advanced-program/solana/sbf-extracted.json']
    evidence={'native':{},'sbf':json.loads((ROOT/'runs/advanced-sbf/9648094784a44ba2aaee9085582cab41/stdout.json').read_bytes())}
    for language,run in (('rust','a130e3f2f7604ba48748db798128f384'),('go','5f79e8918e4a45d7a6e474f5cc05851d')):
        evidence['native'][language]={'grade':json.loads((ROOT/f'runs/advanced-native/{run}/grade.json').read_bytes()),
            'raw':json.loads((ROOT/f'runs/advanced-native/{run}/stdout.json').read_bytes())}
    names.append(save('adv-native-sbf-runtime-review','omni2',
        'ROLE: independent source, isolation and runtime-evidence reviewer; not source author. Review new stdlib Rust/Go admission/compile/run and separate loaded SBF ledger. Nine frozen native cases per language and 29 SBF cases were executed locally; 27 SBF transactions plus two setup rejections, not 29 successful transactions. Check source closure, compiler/runtime/recorder identities, sealed executable, case-label privacy (cases root-only), UID process cleanup, bounds, offline sysroot/toolchain provenance, host observer vs SBF program trust, manual runtime ABI, writable/signer/owner/type/alias/arithmetic/atomic rollback and simulation. Do not reuse native CU/loader expectations: observed SBF CU differs. Source/runtime receipts are trusted local observation, not adversarial execution attestation. Distinguish native-source, host builtin, loaded SBF, CPI, Anchor and token-program support. SDK component notice/license qualification and five old Rust notices remain open; do not close redistribution or general Solana support. Decide decisions.acceptance accept_bounded/reject/incomplete and separate decisions.native_source / decisions.sbf, with exact material fixes and no inferred test execution. Source review only; under2000 words.',
        paths,evidence))
    paths=['specifications/financial/advanced-concentrated-crossing.md','references/advanced_concentrated.py',
        'research/advanced-program/financial/concentrated-freeze.json','assessments/advanced-concentrated-corrected/contracts/Asset.sol',
        'assessments/advanced-concentrated-corrected/contracts/RangePool.sol','assessments/advanced-concentrated-corrected/contracts/Recorder.sol',
        'research/advanced-program/financial/concentrated-controls.json','src/advanced_financial_evidence.py','src/sequence_properties.py',
        'tools/advanced_financial_assurance.py','tools/advanced_financial_trace.py']
    paths += [f'assessments/advanced-concentrated-{control}/contracts/RangePool.sol' for control in ('stale','boundary','rounding','gross','beneficiary')]
    names.append(save('adv-concentrated-source-runtime-review','openai',
        'ROLE: independent combined financial/source/runtime reviewer. Independently re-derive two-range policy/reference, then inspect candidate, recorder, raw original Forge logs and full-state comparison. The earlier mathematics-only reviewer returned advisory accept_bounded but its dispatch remains INCOMPLETE; do not count that as a completed review. This is a distinct source+measurement review now that execution exists. Original recorder API mismatch failed compilation and remains preserved; corrected candidate supplies fixed 30000 assets. All 18 actions/37 financial snapshots match reference; all five required controls mismatch. Critically stale liquidity passes every one of the56 sampled scalar assertions but fails complete22-field comparison. Check actor/calldata binding, direction-specific boundary ownership, segment rounding, fee remainder/credits, balances/custody and rollback. No source-supplied expected values; complete financial state excludes token allowance mappings, explicitly limited. Verify grader cannot pass absent logs; distinguish generic conservation, which intentionally passes conserved but semantically wrong controls, from independent reference equality. Decide decisions.acceptance accept_bounded/reject/incomplete and decisions.concentrated-position-crossing. State any precise missing conditions; no production or universal AMM claim. No execution by reviewer. Under2000 words.',
        paths,{'runtime':[row for row in summary['runtime'] if row['name'].startswith('advanced-concentrated')],
            'clean_original_forge':forge('advanced-concentrated-corrected')}))
    scenarios=('funding-withdrawal','partial-insurance','positive-realization')
    paths=['specifications/financial/advanced-cohort-margin.md','references/advanced_cohort.py',
        'assessments/advanced-cohort/contracts/Cohort.sol',
        'src/advanced_financial_evidence.py','src/sequence_properties.py','tools/advanced_cohort_assurance.py',
        'research/advanced-program/financial/cohort-control-expectations.json','research/advanced-program/financial/cohort-controls.json']
    paths += [f'assessments/advanced-cohort-{scenario}/contracts/Recorder.sol' for scenario in scenarios]
    controls={'funding-sign':'funding-withdrawal','net-maintenance':'funding-withdrawal','close-all':'partial-insurance',
        'keeper-floor':'partial-insurance','insurance':'partial-insurance','debt-reset':'partial-insurance'}
    paths += [f'assessments/advanced-cohort-{scenario}--{control}/contracts/Cohort.sol' for control,scenario in controls.items()]
    names.append(save('adv-cohort-source-runtime-review','omni2',
        'ROLE: independent combined financial/source/runtime reviewer; not author. Review corrected two-account/two-instrument cohort policy, exact reference and separately authored candidate. Local three scenarios supply25 actions,50 complete stored/valued snapshots and113 sampled values, all match. Six source rules over18 scenario pairings yield11 discrepancies and7 unexercised-rule controls, all labels frozen before control execution. Derive signed funding, gross maintenance vs PnL netting, post-withdrawal health, selective realization, ceil keeper cost, capped insurance, accumulated residual debt and conservation with withdrawn_cash. Reader revision1 incorrectly required nonempty ABI-decoder rejection data for malformed fixed-array calldata; preserved mismatch is regraded in revision2 with unchanged raw evidence and labels. This exercises ABI short framing, not a dynamic array-length guard. Check input-only recorder and signed128 lossless packing against1e30 bound, units, complete-state/call binding and absence of vacuous grading. No real assets/authorization/prices/execution liquidity claim. Decide decisions.acceptance accept_bounded/reject/incomplete and decisions.perp-cohort-margin. State source/spec/recorder/missing evidence issues separately, no execution claim; under2000 words.',
        paths,{'runtime':[row for row in summary['runtime'] if row['name'].startswith('advanced-cohort')],
            'original_forge_partial_insurance':forge('advanced-cohort-partial-insurance'),
            'frozen_reference_sha256':'dace90e745d69787448ef919e31ff947bf308a131737b7e4f5b78eb7b09d8c55',
            'other_original_transcript_bindings':[row for row in summary['runtime'] if row['name'] in
                ('advanced-cohort-funding-withdrawal','advanced-cohort-positive-realization')]}))
    register=json.loads((BASE/'requirement-register.json').read_bytes())
    compact={'schema':1,'source_sha256':sha256((BASE/'requirement-register.json').read_bytes()).hexdigest(),
        'stage_counts':register['stage_counts'],'rows':[{key:row.get(key) for key in
            ('id','kind','area','stage','security_guarantee','failure_condition','verification_approaches','unsupported_functionality')}
            for row in register['records']]}
    put(BASE/'register-review-packet.json',encoded(compact))
    names.append(save('adv-register-capability-review','openai',
        'ROLE: independent taxonomy/evidence-tier and actual capability reviewer. Evaluate generated437-record register:340 wider taxonomy conditions plus97 original bounded obligations. Stage0 unsupported,1 documented,2 related tool available,3 bounded model/math,4 bounded implementation,5 independently graded implementation. Wider conditions stay stage1/2 even when a local narrower fixture exists; no comprehensive detection percentage. Review whether units/evidence kinds or available-file presence overstate stage3/4/5, whether stages collapse compiler/proof/model distinctions, whether missing dependencies/methods are clear, and whether taxonomy scope explicitly includes temporary funding/financial assumptions. Capability report is advisory source review, not new executed integration. Do not recount inventories. Propose specific schema/logic corrections with exact source lines. Decide decisions.acceptance accept_bounded/reject/incomplete for this extensible scoped register, never an exhaustive all-attacks taxonomy. No tools/execution, under1600 words.',
        ['defi-security-taxonomy.md','src/requirement_register.py','src/engine_results.py',
         'research/advanced-program/engine-review.json','research/advanced-program/register-review-packet.json']))
    return names


if __name__=='__main__':print(json.dumps({'prepared':prepare()}))
