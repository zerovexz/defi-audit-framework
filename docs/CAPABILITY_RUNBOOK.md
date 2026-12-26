# Reproduce the capability pilot and reward assurance

Use PowerShell in the existing workspace. The checks below read retained inputs and the queue; they make no external AI request. Scoring validates the original corpus, request, receipt and spending-ledger bindings and both isolated exports. `run` verifies and returns the already bound two-run receipt when it exists.

```powershell
# Run from the repository root.
$py = (Get-Command python).Source
& $py -I -S -B tools/capability_benchmark.py run
& $py -I -S -B tools/capability_benchmark.py score
& $py -I -S -B tools/capability_benchmark.py publish
& $py -I -S -B tools/reward_epochs_grade.py
& $py -I -S -B tools/litesvm_notice_index.py --publish
& $py -I -S -B src/assessment.py evidence-routes
& $py -I -S -B tools/evidence_route_examples.py
```

`publish` writes immutable local derived results and accepts an identical retry. It does not publish a site, change a source commitment, reset a request or send an external message. The original AI outputs remain saved; there is no new model evaluation during replay.

## Fresh isolated reward run

The fixed manifest uses Solidity 0.8.30, source-only local admission and the already qualified offline WSL runner. Windows starts the runner; the internal namespace/cgroup setup uses the existing root helper and executes tools without network access as the unprivileged worker. No chain credentials are involved. The runner tears down child processes and its cgroup before releasing scratch state, including cancellation/error paths.

```powershell
$pin = '036474335671a892de64538cdd3d180971ea4bdce231dfe77706b4d356693987'
& $py -I -S -B src/assessment.py enroll reward-epochs --source assessments/reward-epochs --manifest-sha256 $pin --authorize-local-analysis
if ($LASTEXITCODE -ne 0) { throw 'Reward manifest not admitted' }
$job = & $py -I -S -B src/assessment.py start reward-epochs | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $job.status -ne 'completed' -or -not $job.artifact_verified) {
    throw 'Reward run incomplete or unverified'
}
& $py -I -S -B tools/reward_epochs_grade.py --job $job.id --evidence-sha256 $job.evidence_hash
if ($LASTEXITCODE -ne 0) { throw 'Reward reference grading failed' }
& $py -I -S -B src/assessment.py export $job.id
```

A fresh run gets a fresh identity/digest. It does not replace either published canonical binding. For a separate fresh benchmark execution, use the existing enrolled project and export its report; the benchmark comparison continues to grade only its original frozen two runs:

```powershell
$job = & $py -I -S -B src/assessment.py start capability-v1 | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $job.status -ne 'completed' -or -not $job.artifact_verified) {
    throw 'Benchmark run incomplete or unverified'
}
& $py -I -S -B src/assessment.py report $job.id
& $py -I -S -B src/assessment.py export $job.id
```

## Regression and prerequisite checks

```powershell
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl -q
& $py -I -S -B tools/litesvm_preflight.py
& $py -I -S -B tools/litesvm_grade.py
& $py -I -S -B tools/circom_proof_grade.py
& $py -I -S -B tools/mutmut_assurance_grade.py
```

Use the separate [Phase 25 commands](PHASE25_RUNBOOK.md#recheck-the-approved-assertion-plan-and-observed-inputs) to validate and evaluate the existing multi-source assertion plan with its original input and job bindings.

## Regenerate local inventories

```powershell
cmd /d /c 'python -I -S -B tools/defensive_coverage.py --markdown > docs\DEFENSIVE_COVERAGE.md'
cmd /d /c 'python -I -S -B tools/platform_inventory.py > docs\PLATFORM_INVENTORY.md'
cmd /d /c 'python -I -S -B tools/phase26_inventory.py > docs\PHASE26_INVENTORY.md'
```

The benchmark and reward exports are included through the measured-results document's links. Available adapters and distinct methods count qualified existing runtimes; a new fixture or repeated source wrapper does not create a new method.

External dispatch remains blocked by the preserved `reward-review` overrun. `src/external_engineering.py <name>` can reconstruct a request hash offline without credentials. Do not use `--execute-authorized-job` to replay this study; no outstanding charge reconciliation or changed spending decision was recorded. [Results and exact accounting limitation](CAPABILITY_BENCHMARK_RESULTS.md#external-dispatch-and-accounting-stop)
