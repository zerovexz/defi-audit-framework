# Reusable evidence reader contracts

The application exposes existing admitted evidence through one reader: `verification.values(report, package_binding) -> (status, measurements, reason)`. Use `assessment.report` to retrieve and verify the immutable report, then validate the package binding through `verification.validate` or a pinned `read_plan`. A returned quantity retains its property, unit and origin. The assertion evaluator operates on these quantities without using tool-computed expected values as observations.

```powershell
python -I -S -B src/assessment.py evidence-routes
python -I -S -B tools/evidence_route_examples.py
```

The second command rechecks nine prior package bindings and 112 declared measurements across the original eight routes. It reads queue artifacts and pinned plans without launching tools or making external requests. The product workflow now also exposes the qualified native System Program and same-artifact circuit proof routes; its 25 checks invoke their original raw-evidence validation. [Product interface and commands](PRODUCT_WORKFLOW_RUNBOOK.md)

|Route|Completed tool|Admitted scope|Measurement selector|Evidence kind|
|---|---|---|---|---|
|solidity|forge-package|Manifest-approved `recorded_relations` packages|Property and original specification row|implementation|
|vyper|vyper-admitted|Two-component `settlement-v1` with ABI and bytecode checks|`case` 1–19, `metric=value`|implementation|
|native-go|native-admitted|Fixed native accounting protocol|Case plus account-0/1/2 or committed|implementation|
|native-rust|native-admitted|Same reviewed native protocol, separately read Rust result|Case plus account-0/1/2 or committed|implementation|
|formal|spec-assurance|Two-solver bounded financial statements|Control plus domain_nonempty, identity or sample|formal_model|
|state-machine|tlc-settlement|Fixed settlement temporal model|Control plus verified, distinct or queued|state_machine|
|cryptographic|reference-proof|Fixed multiply/square proof-key binding|Control plus accepted|cryptographic_verification|
|mathematical|fraction-models|Reviewed exact-reference controls|Property plus corrected or opposed|mathematical_reference|
|solana-system|litesvm|Qualified native System Program profile; original transcript and three synthetic accounts|Case plus account-before/after, fee, committed or simulation-unchanged|implementation|
|circuit-proof|circom-proof|Qualified same-artifact BN254 field equation and original proof/public replay|Control plus accepted|cryptographic_verification|

Package bindings carry project, manifest digest, input digest, route and measurement definitions. Solidity measurements require `property`, `unit` and `origin`; other routes also require `case` and `metric`. A native balance must use the admitted package's unit. A solver result retains its model evidence kind and cannot promote an implementation requirement.

For example, the approved Go binding `p17-reserve-rollover` extracts `account-a = 10 reserve-unit` from `balanced-cycle` / `account-0` under `P17-NATIVE-SCHEMA`. The Vyper binding `p25-vyper-settlement` extracts `obs-1 = 120 settlement-unit` from row 1. Their complete approved manifest/input bindings and measurements are in [the existing plan](../specifications/assurance/phase25-multisource.json); [the separate key](../tests/labels/p25-multisource.json) pins their jobs. [Exact plan-validation and evaluation commands](PHASE25_RUNBOOK.md#recheck-the-approved-assertion-plan-and-observed-inputs)

Status `available` means the route and bound artifact can be read; individual missing quantities still make dependent assertions incomplete. `incomplete` covers missing completed verified artifacts or expected tool/component data. `unsupported` covers source/input/package mismatch or a missing approved binding. `not_applicable` is an assertion outcome when its reviewed precondition is false. Those meanings remain distinct.

The new `package_evidence.trace` provides a stricter common reader for the capability and reward acceptance graders. It verifies the entire approved Solidity scope, sealed artifact hash, execution-input digest, exact tool list, all seven boolean containment controls, successful Forge test and original event data before exposing numeric rows. It does not select financial labels. A separate pinned reference supplies those labels.

The milestone adds `weighted_lp_evidence.published(root, read_job)` as a coverage consumer of the existing Solidity route. It checks all seven original jobs, the final and narrowly accepted earlier reviews, independently reexecuted frozen expectations, lossless packed states, action/caller/return data, allowances and rational fee reconciliations. It does not replace the generic package/workflow assertion interface with a product-wide named-fixture policy. [Accepted scope and controls](MILESTONE_RESULTS.md) · [Reproduction](MILESTONE_RUNTIME_RUNBOOK.md)

Native Solana educational Rust now has a separate collector/admission/grader route in `solana_native.py` and `solana_native_evidence.py`. Its pinned registry admits only two explicitly reviewed host processors. It is separate from the `solana-system` selector and package-preparation routes above. Processor and observer share a trusted process; source pins and matching transcripts do not establish adversarial observation integrity or execution attestation. SBF, CPI, Anchor, SPL/Token-2022 and cluster equivalence remain unqualified.

General Cargo workspace or arbitrary Vyper execution, broader native/Solana source admission, Move and Cairo require their own admission and independently labeled behavior.
