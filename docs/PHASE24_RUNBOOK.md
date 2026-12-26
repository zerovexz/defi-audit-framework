# Phase 24 reproduction

Run these offline checks from the approved local project in PowerShell.

```powershell
# Run from the repository root.
$py = (Get-Command python).Source
& $py -I -S -B tools/defensive_coverage.py --markdown
& $py -I -S -B tools/platform_inventory.py
& $py -I -S -B tools/phase24_assurance.py
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```

## Verify the reviewed plan against saved observations

```powershell
$plan = 'specifications/assurance/phase24-cross-package.json'
$pin = 'fa268de720c11dc9b958aaf226f39987c31088c82ebfbe412d9d10d3d5999dad'
$bindings = @(
    '--job','credit=48489423e4f945f8a62a35112504a7d8',
    '--job','accrual=e0713315bb4a4fa594ca3948224babca',
    '--job','weighted=4ee36d67f9044acaa139de384596858a',
    '--job','payable=460ea8eeaf4b4466b8d6a16a4da55ebb',
    '--job','storage=68c3262074bf4c0f861ddec1c500fc65',
    '--job','vault=2c495ff2d34e43e2889fd9c8f4bc6b41'
)
& $py -I -S -B src/assessment.py verify-assertions --plan $plan --sha256 $pin --validate-only
& $py -I -S -B src/assessment.py verify-assertions --plan $plan --sha256 $pin @bindings
```

The separately scored portfolio additionally pins each saved artifact through the separate label file. A new approved job can be bound to the corresponding package for direct inspection. The published grading key remains tied to the archived jobs.

## Replay the pinned dual-vault package

The reviewed project is already registered. Run the enrollment line once from a fresh environment with the existing isolated runtime and approved package.

```powershell
$vaultPin = '9c29195b5058f218e544f2bd29e750410fd3272aa0d5200cdbf460bc63883e28'
& $py -I -S -B src/assessment.py enroll p24-vault-comparison-reviewed --source assessments/p24-vault-comparison --manifest-sha256 $vaultPin --authorize-local-analysis
$job = & $py -I -S -B src/assessment.py start p24-vault-comparison-reviewed | ConvertFrom-Json
& $py -I -S -B src/assessment.py report $job.id
& $py -I -S -B src/assessment.py export $job.id
```

Replace the vault job in the earlier command to apply the independent assertions to the new observations. Numeric witnesses and verdicts are reproducible under the pinned assumptions. Job digests include job identity.

## Operator adjudication

The optional record goes in `research/adjudications/<name>.json`. Its schema is `1`. Copy the exact `plan_sha256` and `assessment_sha256` emitted by the verifier into the record. The `decisions` object maps individual assertion IDs to `{"disposition":"needs_review","reason":"..."}`. Other supported dispositions are `acknowledged` and `deferred`. Acknowledgment is available for measured assessment outcomes. Attach the record with `--adjudication` and the lowercase SHA-256 argument `--adjudication-sha256` alongside the original pinned bindings. The original measurements and verdicts remain available in the output.

## Inspect the live review plans

```powershell
& $py -I -S -B src/verification_review.py plan --role worker
& $py -I -S -B src/verification_review.py plan --role primary
Get-Content -Raw -LiteralPath 'research/phase24_provider_receipt.json'
```

The primary plan uses the existing redacted worker receipt. Both one-shot approvals have been consumed. Future live evaluation needs a new authorized packet and independent local grading key.
