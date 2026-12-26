# Prepare an approved educational package

`prepare-package` hashes an explicit file list, checks the declared compiler/profile and a separately authored specification interface, and previews the files it would create. It runs no compiler, package manager, queue job or AI request. Draft publication requires both the recipe digest and the exact preview digest. Executing a draft requires a later, explicit `workflow --execute-approved` with its final workflow digest.

The existing manifest gates, dependency pins and isolated runners remain authoritative. Preparation helps author those inputs; it cannot approve a specification or discover expected behavior from execution output.

## Working example

The complete [reserve recipe](../specifications/preparations/cycle2-reserve.json), [specification interface](../specifications/interfaces/cycle2-reserve.json), [source](../assessments/cycle2-reserve/contracts/Reserve.sol) and [recorder](../assessments/cycle2-reserve/checks/Observe.t.sol) form a standalone example. Copy them to new names when preparing another reviewed local implementation. Change the explicit source list, observation mapping, assumptions and expectations before approving any generated digest.

```powershell
# Run from the repository root.
$recipe = 'specifications/preparations/cycle2-reserve.json'
$recipePin = (Get-FileHash $recipe -Algorithm SHA256).Hash.ToLowerInvariant()
$preview = python -I -S -B src/assessment.py prepare-package --file $recipe --sha256 $recipePin | ConvertFrom-Json
$preview | ConvertTo-Json -Depth 30
# Review source digests, compiler/dependency issues, recording order, units and assertions.
$draft = python -I -S -B src/assessment.py prepare-package --file $recipe --sha256 $recipePin --write-drafts --preview-sha256 $preview.preparation_sha256 | ConvertFrom-Json
$draft.approval_preview | ConvertTo-Json -Depth 30
# After reviewing the exact source and specification, explicitly execute the bound workflow.
python -I -S -B src/assessment.py workflow --file $draft.workflow.path --sha256 $draft.workflow.sha256 --execute-approved
```

Existing identical drafts are reusable. Changed existing files are rejected; use a new recipe/output name or explicitly edit and review your own drafts. Source changes after preview revoke the write digest. Each file is published exclusively; an interrupted multi-file preparation may leave earlier draft files, which an identical retry verifies. No partial draft causes execution.

## Supported package structures

|Route|Explicit input structure|What execution does|
|---|---|---|
|`solidity` / `recorded-relations`|A source root, closed `.sol` source list, one `.sol` recorder, optional pinned documentation|Solc 0.8.30, Cancun, default optimizer and no via-IR; offline Forge measurements through `test_RecordObservations()`|
|`vyper` / `settlement-v1`|Exactly `Custody.vy`, `Settlement.vy`, `CustodyABI.vyi`; compiler 0.4.3|Compile the supplied closure, check the fixed ABIs, deploy both components and execute the existing 19-row recorder|
|`native-go`, `native-rust` / `three-account-u64`|One `native-assessment.json`, schema 1 cases or schema 2 checkpoint transactions|Execute approved data through existing Go/Rust binaries; supplied native implementation source is not compiled|
|`solana-system` / `solana-system-transfer`|No supplied source; the existing pinned profile supplies its dependency and scenario closure|Fresh LiteSVM 0.15.2 / native System Program 4.1.2 simulation, committed transfer and rejected-transaction accounting|

Sources must be inside `assessments/` or `fixtures/`. Symlinks, junctions, escaping paths, duplicate fields/files and inputs exceeding existing bounds are rejected. The preparation command never resolves a dependency from the network. Solidity import diagnostics show each resolved edge and identify missing approved bytes, escaping imports, remappings and unsupported compiler settings. Foundry settings are inspected, and repository scripts are not executed. Compilation still decides language-level syntax, pragma-range and ABI compatibility.

Vyper's standard JSON source map is its only import source. The compiler rejects unresolved imports; compilation does not authorize another file, repository path or dependency. ABI compatibility and the fixed observer restrict the scope even if unrelated Vyper code could compile.

## Specification interface

The interface lives under `specifications/interfaces/` and has `schema`, `description`, `route`, `provenance`, `recording_order`, `measurements` and `checks`. The recipe pins its SHA-256. This is a reusable input format with a review boundary; `human_review_required` describes its state, not a claim that an independent reviewer approved it.

`measurements` maps names to the existing typed reader fields. Solidity selects a property and origin; other routes additionally select the fixed case/metric. `recording_order` explicitly lists the Solidity observation names in emitted row order. JSON object key sorting cannot change that order. Other routes use their existing case/metric selectors and an empty order list.

Each check supplies its ID, documented requirement, purpose, assumptions, limit, optional applicability condition and typed relation. Preparation injects only the selected package alias and the calculated manifest/input digests. It validates names, bounds, dimensions, property uniqueness, applicability syntax and requirement IDs through the existing verifier. It does not establish that the asserted policy is economically correct. Expected values and relation choices must come from independently reviewed requirements or calculations, with their provenance recorded.

Cycle 3 adds explicit conversion of a typed expression. A conversion declares `op: "convert"`, `operand`, `from_unit`, output `unit`, positive bounded `numerator` and `denominator`, `rounding: "floor"` or `"ceil"`, and printable `basis` text. The operand must have the declared source unit; source and destination must differ. Existing floor/ceil scaling keeps its original unit. A fixed conversion does not query a price source, prove a market price or authorize mixed-unit addition. The approval preview lists every conversion and its basis. Formatted assertion/interface JSON is now bounded at 128 KiB; the existing 96-check, 64-measurement, expression-depth and source-size bounds are retained. The original 94-check basket specification demonstrated the old file-size and conversion limitations before either was changed.

Solidity preparation generates a raw recording schema alongside the package manifest, schema-2 assertion plan and workflow binding. Recorder operands carry no policy authority. The supplied recorder must emit the explicit row order. Vyper/native/Solana profiles reuse their already pinned recorders or output framing. No script from an unfamiliar repository is imported or run during authoring.

## Accounting authoring assistance

`assertion-template` expands an explicit conservation, partition or rollback relation into the existing assertion grammar. For example, the following creates the check that cash plus received units equals the declared 90 initial units:

```powershell
python -I -S -B src/assessment.py assertion-template --template conservation --id total-reserve --requirement composition-accounting --unit reserve-unit --fact cash --fact received --total 90 --assumptions '90 initial internal units; no later funding or burn.' --limit 'Only the reviewed local lifecycle.'
```

`partition` compares the first fact with the sum of the remaining facts. `rollback` compares exactly two facts. Both omit `--total`. The command returns a check and its required fact units, writes no file and makes no execution/provider request. Bind those facts to their reviewed properties/cases/metrics in the interface, and review the applicability conditions. A template expands the chosen relation; it never supplies an observed value as an expected value.

`conversion` compares the explicitly converted first fact with a second fact in the target unit. All price/scale parameters are mandatory; the command neither guesses units nor obtains a live quote:

```powershell
python -I -S -B src/assessment.py assertion-template --template conversion --id a-quote --requirement stable-basket-recovery --unit quote-unit --fact a-units --fact a-value --from-unit asset-a-unit --numerator 2 --denominator 1 --rounding floor --basis 'Fixed educational A price: two quote units per A.' --assumptions 'No live prices or external feed.' --limit 'Reviewed local valuation only.'
```

## Evidence and approval

Workflow preview identifies compiler/profile, dependency availability, source digests, engine roles, assumption limits and missing scope. Fresh profile jobs use `vault-models`; Solidity retains `vault-package`. Two native language selectors bound to the same approved scope share one job. Resume checks the original full approval snapshot and never submits a replacement for a terminal task.

The workflow checks artifact/input/scope identity and containment before comparison. New Vyper evidence is reconstructed from raw compiler and Forge outputs; native balances are reconstructed from each language's raw stdout, framing controls and checkpoint hashes. Editing a summarized measurement and recomputing the receipt digest does not make it admissible. Solana uses the original qualified transcript checks. Mathematical, temporal and proof readers retain their own meanings and do not become new execution modes.

The fixed System Program evidence reader verifies the assertion package's project against a freshly reconstructed allowlisted scope. It can consume an approved fresh run as pinned evidence without requiring the historical pilot project name. The pinned executable, runtime, owner/account identities, fees, containment, complete transcript and exact profile remain required. The separate milestone native Rust collector admits two reviewed educational host processors; it is outside package preparation and provides no general custom/SBF program admission. [Milestone route and reproduction](MILESTONE_RUNTIME_RUNBOOK.md)

Assessment readiness now blocks unknown required capabilities, missing observation specifications, incompatible compilers/languages and incompatible recorded-relations sources. Intentional compile-only and the established legacy review modes retain their specific rules. A ready preview still records execution as unmeasured; dependency-file presence and a plan do not establish an observed financial result.

All examples require a local Windows session with the existing WSL runner permissions. The isolated workloads run under the existing unprivileged namespace and resource/egress restrictions. Preview/authoring needs no runtime privilege. The queue owns process cleanup and the temporary sandbox lifecycle. None of these commands establishes production assurance.

[Cycle 2 results](PRODUCT_CYCLE2_RESULTS.md) · [Workflow runbook](PRODUCT_WORKFLOW_RUNBOOK.md) · [Required provider decision](PROVIDER_ACCOUNTING_ACTIONS.md)
