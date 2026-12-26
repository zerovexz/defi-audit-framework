# Phase 22 reproduction

Run these commands in PowerShell from the approved local project. The WSL runner uses the existing locked dependencies and offline package profiles. The offline checks do not use provider credentials.

```powershell
# Run from the repository root.
$py = (Get-Command python).Source
& $py -I -S -B src/assessment.py requirement-coverage
& $py -I -S -B tools/platform_inventory.py
& $py -I -S -B tools/phase22_benchmark.py
& $py -I -S -B tools/coverage_benchmark.py
& $py -I -S -B src/evidence_heldout.py verify-local
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```

## Enroll from the supplied pins

The current project already has these profiles. In a fresh checkout with the same isolated runtime, run the registrations after independently confirming the three manifests against these exact pins.

```powershell
$payablePin = '0f89ff2630f5b3490526a76d57472160019079c92b576947ab3f9a6af3152f95'
$namespacePin = '8afdbb3a89bd329c9eaa573371af29cee7b2ff729c6bce1c6b2878a59fde1602'
$goPin = 'a431597c80b57c45953aaff2ea28187fb382c487e24ef327b14d68802b87000a'
& $py -I -S -B src/assessment.py enroll p22-payable-recovery --source assessments/p22-payable-recovery --manifest-sha256 $payablePin --authorize-local-analysis
& $py -I -S -B src/assessment.py enroll p22-namespace-upgrade --source assessments/p22-namespace-upgrade --manifest-sha256 $namespacePin --authorize-local-analysis
& $py -I -S -B src/assessment.py models p22-go-vendor --module P --engine staticcheck --go-source assessments/p22-go-vendor --go-sha256 $goPin --authorize-local-analysis
```

## Re-run in separate CLI processes

```powershell
$jobs = @{}
foreach ($name in @('p22-payable-recovery','p22-namespace-upgrade','p22-go-vendor')) {
    $job = & $py -I -S -B src/assessment.py start $name --queue-only | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or !$job.id) { throw "Queue failed for $name" }
    & $py -I -S -B src/assessment.py resume $job.id | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Resume failed for $name" }
    $report = & $py -I -S -B src/assessment.py report $job.id | ConvertFrom-Json
    if (!$report.artifact_verified -or $report.status -ne 'completed') { throw "Review $($job.id)" }
    $export = & $py -I -S -B src/assessment.py export $job.id | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw "Export failed for $name" }
    $before = (Get-FileHash -LiteralPath $export.export).Hash
    & $py -I -S -B src/assessment.py resume $job.id | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Completed resume failed for $name" }
    & $py -I -S -B src/assessment.py export $job.id | Out-Null
    if ($LASTEXITCODE -ne 0 -or $before -ne (Get-FileHash -LiteralPath $export.export).Hash) {
        throw "Export changed for $name"
    }
    $jobs[$name] = $job.id
}
& $py -I -S -B tools/phase22_benchmark.py --payable $jobs['p22-payable-recovery'] --namespace $jobs['p22-namespace-upgrade'] --go-vendor $jobs['p22-go-vendor']
```

The grader uses pin-checked labels outside all three fixtures. It compares implementation observations and exact static finding locations. Whole-job digests differ across fresh runs because the evidence binds individual job identities and measurements. An identical export retry for the same job preserves the bytes. Restore the Go compiler and linter from the Phase 19 pins if they are missing. Review the Go package manifest and upstream provenance before replacing any dependency. [Go setup](PHASE19_RUNBOOK.md#restore-the-pinned-native-analysis-runtime) · [Go dependency provenance](../assessments/p22-go-vendor/README.md)
