# Phase 23 reproduction

Use PowerShell from the approved project directory. Ordinary runs use the existing local isolation and require no provider credentials.

```powershell
# Run from the repository root.
$py = (Get-Command python).Source
& $py -I -S -B src/assessment.py requirement-coverage
& $py -I -S -B tools/platform_inventory.py
& $py -I -S -B tools/phase23_assurance.py
& $py -I -S -B tools/coverage_benchmark.py
& $py -I -S -B src/evidence_credit_review.py verify-local
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```

## Financial and educational replay

The credit profile is already registered here. Use the registration once in an environment that has the approved fixture and existing runtimes.

```powershell
$pin = '5eabeae504792e808e2912ccfd325c38c4b6c302e3f4855f77808ed96c9e8243'
& $py -I -S -B src/assessment.py enroll p23-credit-recovery --source assessments/p23-credit-recovery --manifest-sha256 $pin --authorize-local-analysis

$job = & $py -I -S -B src/assessment.py start p23-credit-recovery | ConvertFrom-Json
& $py -I -S -B tools/phase23_assurance.py --job $job.id
& $py -I -S -B src/assessment.py export $job.id

$edu = & $py -I -S -B src/assessment.py start p10-lending | ConvertFrom-Json
& $py -I -S -B src/assessment.py evaluate $edu.id --key p10-lending --key-sha256 1b4444dbd952c09a7f08f79400fb2dbb0f58d4773e73696712c2f4e34a389fa8
& $py -I -S -B src/assessment.py export $edu.id
```

## Restore into fresh state

This restores the saved selected jobs into a newly initialized SQLite environment beneath `runs/restores`. The current queue stays in place. The archive pin comes from the creation receipt and must be retained separately. Use the generated new path for each repetition.

```powershell
$target = 'p23-restore-' + [guid]::NewGuid().ToString('N').Substring(0,12)
$backupPin = '5154df8875036176565be6e9eb5825357cc4ed318054f2b73b78525dfb57fe57'
& $py -I -S -B src/assessment_backup.py restore p23-credit-baseline --sha256 $backupPin --destination $target
& $py -I -S -B tests/test_assessment_backup.py -q
$path = 'runs/exports/48489423e4f945f8a62a35112504a7d8.json'
(Get-FileHash -LiteralPath $path).Hash -eq (Get-FileHash -LiteralPath "runs/restores/$target/$path").Hash
```

To create a new backup from other approved quiescent Solidity jobs, use one `--job` per selected ID. Keep the emitted pin in trusted storage.

```powershell
$name = 'p23-snapshot-' + [guid]::NewGuid().ToString('N').Substring(0,12)
& $py -I -S -B src/assessment_backup.py create $name --job 48489423e4f945f8a62a35112504a7d8
```

## Locked Cargo and Clippy replay

If the local Rust archives are missing, download the four official components and compare each against the committed lock before running the approved pilot. The launcher checks the same pins again and extracts binaries and libraries directly. It does not invoke upstream installation scripts.

```powershell
$lock = Get-Content -Raw -LiteralPath 'tools/locks/rust-1.92.0-native-tools.json' | ConvertFrom-Json
$archives = [IO.Directory]::CreateDirectory((Join-Path $PWD 'rust-download'))
foreach ($item in $lock.components.PSObject.Properties) {
    $artifact = $item.Value
    $dest = Join-Path $archives.FullName ([IO.Path]::GetFileName($artifact.url))
    if (!(Test-Path -LiteralPath $dest)) { Invoke-WebRequest -Uri $artifact.url -OutFile $dest }
    if ((Get-FileHash -LiteralPath $dest).Hash.ToLowerInvariant() -ne $artifact.sha256) { throw 'Rust component digest mismatch' }
}
$raw = wsl -d Ubuntu-24.04 -u root --exec /bin/bash /mnt/d/path/to/defi-audit-framework/tools/cargo_assurance.sh
if ($LASTEXITCODE -ne 0) { throw 'Locked Rust assessment incomplete' }
$raw | & $py -I -S -B tools/cargo_assurance.py grade
```

The expected lint label is never mounted into the WSL evaluation environment. The grading command runs separately on the host.

## Inspect the live review without sending anything

```powershell
& $py -I -S -B src/evidence_credit_review.py plan --role primary
& $py -I -S -B src/evidence_credit_review.py plan --role worker
Get-Content -Raw -LiteralPath 'research/phase23_provider_receipt.json'
```

Both one-shot approvals have been consumed. Live reproduction requires a fresh authorized packet. Previous measurements and the grading key stay local.
