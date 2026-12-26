"""Focused independent engineering and review packets; one shared Omni generation at a time."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from milestone_packets import save


def prepare():
    names=[]
    names.append(save('adv-engine-status-implementation','openai',
        'ROLE: independent existing-engine reliability engineer. OWNERSHIP: complete proposed replacement tools/package_worker.py and tools/curve_fee_worker.py, plus focused tests; lead alone applies shared-file edits. OUTPUT modified existing modules under research/advanced-program/engine-proposals/package_worker.py and curve_fee_worker.py; new tests tests/test_advanced_engine_status.py. Fix requested optional layout/upgrades/scan statuses not entering aggregate completion; required stages that time out, skip, fail or disappear must never leave package_checks_completed. Retain absent optional stages as unrequested. Explicitly reject empty CurveSim cases/observations and duplicate/missing/malformed identities; strict numeric bool/int/negative checks for reviewed financial domain; no vacuous success. Provide meaningful stubbed contract tests of aggregation and input/output failures plus a valid acceptance. Do not change hashes, runner or grading expectations. Tools denied, no execution claims. Identify compatible existing downstream behavior from supplied source.',
        ['tools/package_worker.py','tools/curve_fee_worker.py','tools/package_layout.py','src/engine_results.py','tests/test_product_workflow.py']))
    names.append(save('adv-quint-trace-implementation','omni2',
        'ROLE: independent Quint evidence-validation engineer. OWNERSHIP: new tools/quint_trace_validation.py, tests/test_quint_trace_validation.py and proposed complete phase26_engines.py under research/advanced-program/engine-proposals/phase26_engines.py. From supplied settlement model, validate every state/initial state and transition in emitted ITF witness for the opposed case, immutable totals, per-action lifecycle, and terminal predicate independently from Quint stdout. Reject malformed, duplicate keys, booleans, impossible transitions, changed state sets, truncation and invalid terminal witnesses. Keep successful partition run accurately labeled sampled invariants only; if no success ITF exists do not invent a witness. Preserve all other engine behavior; no proofs or universal liveness claims. Tools denied, no execution. Include tests that discriminate full valid trace from a trace with plausible terminal state but impossible intermediate state. Proposed changes only in owned files.',
        ['tools/phase26_engines.py','fixtures/engine-expansion/settlement_gate.qnt','tools/phase26_entry.py']))
    names.append(save('adv-crypto-relationships-implementation','openai',
        'ROLE: independent cryptographic evidence binding engineer. OWNERSHIP: new tools/circom_relationships.py, tests/test_circom_proof_relationships.py; complete proposed replacement worker at research/advanced-program/engine-proposals/circom_proof_worker.py. Strengthen control/statement/proof relationship validation from supplied Go prover and replay source. Verify complete controls, strict types and sizes, public input relationships, valid/wrong_public proof reuse, invalid_proof exact recorded corruption relationship if defined, zero/field_wrap/above_byte semantics; match compiler statement/r1cs/sym bindings and replay identities. Reject substitutions, missing controls, wrong public, malformed proof hex; no hardcoded unexplained digest invented. Empty outcomes fail gracefully. Preserve parameter/setup trust unresolved and common gnark implementation dependence. Do not install/change binaries or claim cryptographic independence. Tools denied/no execution. Return exact source-supported limits and complete tests.',
        ['tools/circom_proof_worker.py','fixtures/proofs/circom/main.go','fixtures/proofs/circom/import.go','fixtures/proofs/replay/main.go']))
    names.append(save('adv-concentrated-reference-review','omni2',
        'ROLE: independent financial specification/mathematical reviewer; not the reference or candidate author. Review supplied exact two-range policy and Fraction reference. Re-derive segment integrals, boundary direction ownership, ceil-input/floor-output, fee split/remainder, reserves vs custody and claim conservation. Check all fixed expectations and rejection semantics; identify source/reference disagreement and missing controls without weakening policy. No runtime claim. Decide decisions.acceptance accept_bounded/reject/incomplete. Return precise corrections if needed, under1500 words. No implementation source supplied.',
        ['specifications/financial/advanced-concentrated-crossing.md','references/advanced_concentrated.py','research/advanced-program/financial/concentrated-freeze.json']))
    names.append(save('adv-cohort-reference-review','openai',
        'ROLE: independent cohort specification/mathematical reviewer; not author. Check corrected policy and exact integer reference/frozen fixtures. Re-derive signed funding, gross notionals, postwithdrawal maintenance, selective realization, keeper rounding, insurance cap, residual debt accumulation and signed conservation including withdrawn_cash. Distinguish complete-state fixtures from replay engine, check all three scenarios and 113 scalar expectations. Find policy errors, untested preconditions, incorrect signed equality. No implementation source, execution or production assertion. Decide decisions.acceptance accept_bounded/reject/incomplete, exact corrections and limits, under1500 words.',
        ['specifications/financial/advanced-cohort-margin.md','references/advanced_cohort.py','research/advanced-program/financial/cohort-freeze.json']))
    return names


if __name__=='__main__':print(json.dumps({'prepared':prepare()}))
