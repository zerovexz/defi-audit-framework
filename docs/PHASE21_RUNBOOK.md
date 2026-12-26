# Phase 21 reproduction

Use PowerShell from the project directory. Rechecking artifacts, grading archived provider replies and running benchmark scopes are offline.

```powershell
# Run from the repository root.
$py = '.\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py)) { $py = (Get-Command python).Source }

& $py -I -S -B src/assessment.py requirement-coverage
& $py -I -S -B src/assessment.py workstreams
& $py -I -S -B tools/platform_inventory.py
& $py -I -S -B tools/coverage_benchmark.py
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```

The inventory generator checks both the saved exports and the queue. The benchmark grader checks the ten saved job digests, the existing Phase 10 label commitments, the Phase 17 opposed Vyper labels and the two source-policy control files. Its AI section regrades verdicts and citations from the pinned live receipt.

## Fresh benchmark replay

```powershell
$cases = @('p10-rewards','p10-vault','p10-lending','p10-governance','p10-amm',
           'p17-vyper-preview-v2','p17-vyper-rounding-control-v2',
           'p18-hardhat-window','p18-hardhat-clock-control','p19-go-ledger')
$receipts = [ordered]@{}
foreach ($name in $cases) {
    $job = & $py -I -S -B src/assessment.py start $name | ConvertFrom-Json
    if (!$job.id) { throw "No queued job for $name" }
    $report = & $py -I -S -B src/assessment.py report $job.id | ConvertFrom-Json
    if (!$report.artifact_verified) { throw "Artifact verification failed for $name" }
    $receipts[$name] = @{ job = $job.id; sha256 = $report.evidence_hash; status = $report.status }
}
$file = 'runs/phase21-replay-' + [guid]::NewGuid().ToString('N') + '.json'
$receipts | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $file -Encoding utf8NoBOM
& $py -I -S -B tools/coverage_benchmark.py --jobs $file
```

The intentionally incorrect Vyper fixture returns a failed job with verified runtime measurements. Its known failed controls are counted as detected only after its artifact and manifest match the separate labels. Incomplete tools and unassessed rows stay separate from misses and false positives.

## Inspect the numeric evidence

```powershell
& $py -I -S -B src/assessment.py report 4ee36d67f9044acaa139de384596858a
& $py -I -S -B src/assessment.py report 66b08c85a854406f869201de707cad40
& $py -I -S -B tests/test_phase19.py
```

For the three weighted cases, compute the exact output as `floor(y × (1 − (x / (x + net))²))` for inputs `(1000,1000,97)`, `(1097,831,45)` and `(2,9,1)`. Require gross custody to equal priced input reserves plus fees, and the two LP fee totals to sum to accrued fees. Compare the six StableSwap measurements with their recorded integer intervals. The tests cross-check the weighted integer implementation against exact Fraction arithmetic across the bounded fixture grid.

[Audit results](PHASE21_RESULTS.md) · [Current coverage record](PLATFORM_INVENTORY.md) · [Historical observation crosswalk](../specifications/requirement-evidence-v7.json)
