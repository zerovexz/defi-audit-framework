# Reproduce the Astra handover

Run these commands from the existing project. All commands below are local except a deliberately authorized future `live` review. The handover smoke-test approval has already been consumed.

Current development sessions use GPT-6.1 Sol Ultrafast (`openai/gpt-6.1-sol-ultrafast`). Archived Astra labels describe earlier work. The application-specific Omni review configuration at the end of this document is historical; migrating that application configuration is a separate change.

```powershell
# Run from the repository root.
$py = (Get-Command python).Source
& $py -I -S -B tools/astra_vault_assurance.py --job a2e59c6b11cf492b8814e5efbc07b288 --evidence-sha256 83a51a02bc2b6c14f78e00e365550c7697f762860374e99396a75cccc9757b94
& $py -I -S -B tools/payout_assurance_grade.py b180c178ff774f518004a3c891a5dbe3
& $py -I -S -B tools/defensive_coverage.py --markdown
& $py -X utf8 -I -S -B tools/platform_inventory.py
& $py -I -S -B src/assessment.py external-services
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```

## Repeat the isolated fixtures

These two project names are registered now. For a fresh project state, admit the exact inputs with the existing required approval and named profile.

```powershell
& $py -I -S -B src/assessment.py enroll astra-vault-unwind --source assessments/astra-vault-unwind --manifest-sha256 6ef2cc8d09b79b76cbf26b78bfb94b02e0030f5654d6df463f8ea47c02fb6064 --authorize-local-analysis
& $py -I -S -B src/assessment.py models astra-payout --profile payout-test-assurance

foreach ($name in 'astra-vault-unwind','astra-payout') {
    $job = & $py -I -S -B src/assessment.py start $name | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or -not $job.id) { throw "Run failed for $name" }
    $report = & $py -I -S -B src/assessment.py report $job.id | ConvertFrom-Json
    if (-not $report.artifact_verified -or $report.status -ne 'completed') { throw "Unverified run for $name" }
    & $py -I -S -B src/assessment.py export $job.id
    if ($name -eq 'astra-vault-unwind') {
        & $py -I -S -B tools/astra_vault_assurance.py --job $job.id --evidence-sha256 $report.evidence_hash
    } else {
        & $py -I -S -B tools/payout_assurance_grade.py $job.id
    }
}
```

Fresh runs receive fresh IDs. The published coverage anchor is bound to the exact archived job and digest. The vault rubric contains a separate model over fixed input data. The payout rubric separates test-suite observations from exact output equivalence over the finite domain. [Vault package](../assessments/astra-vault-unwind/README.md) · [Payout assurance](ASTRA_PAYOUT_ASSURANCE.md)

## Repeat the Mutmut and circuit follow-up

The Mutmut grader verifies the three already archived jobs. The builder reads only the project's pinned wheelhouse and verifies that an existing runtime and lock reproduce byte-for-byte.

```powershell
& $py -I -S -B tools/build_mutmut.py
& $py -I -S -B tools/mutmut_assurance_grade.py
& $py -I -S -B -m unittest discover -s tests -p test_mutmut_assurance.py -v
& $py -I -S -B -m unittest discover -s tests -p test_phase12.py -v
```

The two project names below are registered in this workspace. In a fresh project state, register them once with `models astra-mutmut-r4 --profile arithmetic-test-assurance` and `models p13-proof-r2 --module Q --engine circuit --engine gnark`, respectively.

```powershell
foreach ($name in 'astra-mutmut-r4','astra-mutmut-r4','astra-mutmut-r4','p13-proof-r2') {
    $job = & $py -I -S -B src/assessment.py start $name | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $job.status -ne 'completed' -or -not $job.artifact_verified) {
        throw "Unverified run for $name"
    }
    & $py -I -S -B src/assessment.py export $job.id
    if ($LASTEXITCODE -ne 0) { throw "Export failed for $($job.id)" }
}
```

Fresh jobs are reproducibility runs with new IDs. Compare their measurements with the expected matrix and circuit controls in the [accepted results](ASTRA_MUTMUT_CIRCUIT_RESULTS.md); the acceptance grader continues to use the published job and evidence pins. The gnark controls exercise their own range-bounded relation. To reproduce the inventory outputs:

```powershell
cmd /d /c 'python -I -S -B tools/defensive_coverage.py --markdown > docs\DEFENSIVE_COVERAGE.md'
cmd /d /c 'python -I -S -B tools/platform_inventory.py > docs\PLATFORM_INVENTORY.md'
cmd /d /c 'python -I -S -B tools/phase26_inventory.py > docs\PHASE26_INVENTORY.md'
```

## Repeat the System Program pilot

The source preflight reads only retained inputs. The WSL builder needs root for namespace and cgroup setup and runs Cargo offline as UID 65534. It publishes a new binary only when its checks pass and requires byte equality with an existing binary. Both published job exports are checked by the default grader.

```powershell
& $py -I -S -B tools/litesvm_preflight.py
wsl -d Ubuntu-24.04 -u root --exec /bin/bash tools/build_litesvm.sh
& $py -I -S -B tools/litesvm_grade.py
& $py -I -S -B -m unittest discover -s tests -p test_litesvm_evidence.py -q
```

`astra-system-transfer` is already registered. For a fresh project state, register once with `models astra-system-transfer --profile solana-system-transfer`. Run and grade a fresh receipt:

```powershell
$job = & $py -I -S -B src/assessment.py start astra-system-transfer | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $job.status -ne 'completed' -or -not $job.artifact_verified) {
    throw 'Unverified System Program run'
}
& $py -I -S -B tools/litesvm_grade.py --job $job.id --evidence-sha256 $job.evidence_hash
if ($LASTEXITCODE -ne 0) { throw 'System Program grading failed' }
& $py -I -S -B src/assessment.py export $job.id
```

The exact scope is three synthetic accounts, built-in System Program transfers, simulation and rollback. The [qualification record](LITESVM_DEPENDENCY_QUALIFICATION.md) retains the license notice gap and measured balance table.

## Repeat the Circom proof

The Go 1.27.2 builder restores its modules from the retained file proxy in a fresh directory. It checks the pinned sources, module checksums, linked module set and both output hashes before publication. It uses `purego` to avoid absolute module-cache paths in assembly. The trusted Windows Go toolchain cross-compiles the fixed source packages. Both proof executables run inside the existing WSL jail.

```powershell
& $py -I -S -B tools/build_circom_proof.py
& $py -I -S -B tools/circom_proof_grade.py
& $py -I -S -B -m unittest discover -s tests -p test_circom_proof_evidence.py -q
```

`astra-circom-proof` is already registered. For a fresh project state, register once with `models astra-circom-proof --profile circom-conservation-proof`. Run a new setup and proof experiment:

```powershell
$job = & $py -I -S -B src/assessment.py start astra-circom-proof | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $job.status -ne 'completed' -or -not $job.artifact_verified) {
    throw 'Unverified Circom proof run'
}
& $py -I -S -B tools/circom_proof_grade.py --job $job.id --evidence-sha256 $job.evidence_hash
if ($LASTEXITCODE -ne 0) { throw 'Circom proof grading failed' }
& $py -I -S -B src/assessment.py export $job.id
```

Fresh keys and proofs differ. The compiled R1CS and symbol bytes, seven outcomes and fixed executable hashes must agree with the [accepted results](CIRCOM_PROOF_RESULTS.md). Default grading checks both published jobs and requires different verification keys. Regenerate all three inventory documents with the commands above after changing a published coverage binding.
