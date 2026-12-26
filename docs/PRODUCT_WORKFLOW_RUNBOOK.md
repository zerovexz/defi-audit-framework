# Approved package workflow commands

The commands below use the existing queue and isolated local runner. Preview reads the pinned package closure and reviewed assertions. Execution requires the exact workflow digest and `--execute-approved`. They do not call an AI provider.

Cycle 2 adds [`prepare-package` and accounting assertion templates](PRODUCT_PACKAGE_PREPARATION.md), followed by the same explicit workflow approval. Fresh execution now also supports the existing Vyper settlement, Go/Rust data and fixed Solana System Program profiles. [Measured cycle-2 results and saved identities](PRODUCT_CYCLE2_RESULTS.md). Native data execution does not compile supplied implementation source.

Cycle 3 adds explicit unit conversion and conversion templates, a bounded larger assertion/interface file, and fresh System Program evidence reuse under its exact approved project/profile. [Cycle-3 package effort, candidates, evidence contributions and commands](PRODUCT_CYCLE3_RESULTS.md). The original workflow and frozen grading keys remain usable.

```powershell
# Run from the repository root.
$py = (Get-Command python).Source
$file = 'specifications/workflows/settlement-accepted.json'
$pin = '1e5f0ad2078d215f0f73b18b60ae198d8e61b89fcc1b5963c0dfb8c8bff1c7cc'
& $py -I -S -B src/assessment.py workflow --file $file --sha256 $pin
& $py -I -S -B src/assessment.py workflow --file $file --sha256 $pin --execute-approved
```

This accepted implementation satisfies all 76 reviewed assertions. Its global conclusion remains incomplete because production behavior is explicitly unassessed. Exit code 2 preserves that gap. Check `conclusion.checked_scope_status` and each individual check; a completed tool or a global count cannot replace them.

Use the saved workflow identity to inspect or continue existing work without submitting another task. Resume verifies the original pinned approval and continues only the existing jobs; completed and failed tasks retain their terminal states.

```powershell
& $py -I -S -B src/assessment.py workflow-report 462f96fa444e479c9b2680e2502acb2c
& $py -I -S -B src/assessment.py workflow-report d185c95954d543b1a08fae6078d9c5b4 --format json
& $py -I -S -B src/assessment.py workflow-report 8151de8c51bf4778ad2c43eed630c9e4
& $py -I -S -B src/assessment.py workflow-resume 462f96fa444e479c9b2680e2502acb2c
```

The source-defect workflow returns code 3 and preserves eleven violated checks. Compiler failure returns code 2 and keeps all checks incomplete. Preview or independently execute either reviewed control with its own exact approval:

```powershell
& $py -I -S -B src/assessment.py workflow --file specifications/workflows/settlement-broken.json --sha256 2fb9a3a49163ea722068bde7e0f25121c7608b67b9c826ff75ab1ddbc2e1cfda --execute-approved
& $py -I -S -B src/assessment.py workflow --file specifications/workflows/settlement-compile-failure.json --sha256 c2d865c28d5051e41a22a39734945fd88b346a726c43989697c38baf7d2760d7 --execute-approved
```

Existing independently pinned evidence can use the same workflow without relaunching its original tools:

```powershell
& $py -I -S -B src/assessment.py workflow-report c03be260684a4c30b27828c73b28026f
& $py -I -S -B src/assessment.py workflow-report 0a95d9a688b241f5b72aa98cc0951a56
& $py -I -S -B src/assessment.py evidence-routes
& $py -I -S -B src/assessment.py capabilities
```

The first report includes Solidity, Vyper, Go, Rust, formal, temporal, original proof-vector and mathematical reference routes. The second uses qualified native System Program quantities and same-artifact field proof controls. Their creation-file pins are retained in [product inputs](../research/product-cycle1/inputs.json) and [runtime reader inputs](../research/product-cycle1/runtime-reader-inputs.json).

To add another reviewed source package, place its source/recorder closure under `assessments/` and use the existing manifest schema. The local recorder must emit the reviewed numeric row format. Put independent expected behavior and unit-aware conditions in a separately approved schema-2 assertion plan under `specifications/assurance/`. A workflow under `specifications/workflows/` binds each alias either to `execute` with source/manifest pin or to `evidence` with job/artifact pin. The assertion plan separately fixes project, manifest, execution-input digest, route and measurement origins. Review these identities before invoking execution. No package build script, provider request or financial specification is inferred from unfamiliar source code.

Prepare an AI review packet or import a pinned external opinion separately:

```powershell
& $py -I -S -B src/assessment.py workflow-advisory 462f96fa444e479c9b2680e2502acb2c
# After separately authorized review, place the exact JSON opinion under research/advisories/.
# The import verifies its SHA-256 and assessment digest; it sends no request.
# & $py -I -S -B src/assessment.py workflow-advisory <workflow-id> --opinion research/advisories/review.json --sha256 <exact-opinion-sha256>
```

The current packet has 76 cited facts and no tools or repository access. An opinion is advisory and separately stored; disagreements and unreviewed checks remain visible. The provider accounting stops have not been cleared by this interface.

Recheck the frozen workflow evaluation and relevant regressions:

```powershell
& $py -I -S -B tools/product_evaluation.py score
& $py -I -S -B -m unittest discover -s tests -p test_product_workflow.py -v
& $py -I -S -B -m unittest discover -s tests -p test_product_evaluation.py -v
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl -q
```

The fourteen-case corpus/key are immutable. The standalone AI, evidence AI and reviewed AI arms are explicitly unrun. No local replay sends those packets or resets the accounting stop. Preparation scripts create new input files only if absent and reject changed existing bytes.
