# Phase 13 local workflows

Run from the existing project root in PowerShell. All assessment jobs use the existing offline WSL queue and need zero credentials. Runtime downloads below are for reconstructing an installation.

```powershell
# Run from the repository root.
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py requirements
& $python -I -S -B src/assessment.py inventory
& $python -I -S -B src/assessment.py research-status
& $python -I -S -B src/assessment.py plan p13-recovery
& $python -I -S -B src/assessment.py dashboard p13-recovery --debug
$job = & $python -I -S -B src/assessment.py start p13-recovery --queue-only | ConvertFrom-Json
& $python -I -S -B src/assessment.py resume $job.id
& $python -I -S -B src/assessment.py report $job.id
& $python -I -S -B src/assessment.py export $job.id
```

Additional enrolled scopes are `p13-stableswap`, `p13-layout`, `p13-settlement`, `p13-native-parity`, and `p13-proof`. Run each using `start <project>`. Reports distinguish execution status, individual property verdicts, seeded measurement controls and incomplete evidence. A task may complete with a verified discrepancy. Export files are write-once and tied to the job ID.

## Plan a reviewed local package

1. Use `ingest <new-name> --source assessments/<local-folder> --authorize-local-metadata` and `plan <new-name>` for a passive inventory. Use another unused name for admission.
2. Review sources, reviewed local test harness, build route and assumptions. For a Solidity package use the existing manifest gate. In a version 2 relation specification, each property names a requirement ID from `requirements`. A generic requirement describes applicable categories, assumptions and expected behavior. The package specifies concrete controls, expected relations and explanatory limits. Existing version 1 relation files still run.
3. Use `enroll` with the reviewed manifest digest and the explicit authorization flag. The saved plan shows selected runtimes, unavailable runtimes and suggested requirements still lacking an approved binding. Category or language alone cannot schedule checks. Go, Rust/Cargo and Circom metadata may be inventoried, while executable general package admission remains scoped to Solidity. The proof and native model adapters use fixed reviewed inputs.

Example reenrollment of the reviewed withdrawal package.

```powershell
& $python -I -S -B src/assessment.py enroll p13-recovery-repeat --source assessments/p13-recovery --manifest-sha256 8af7728c555d3be5b5cba879e64cd3d47537203b207bfb31ca8bb2021979a6d6 --authorize-local-analysis
& $python -I -S -B src/assessment.py plan p13-recovery-repeat
& $python -I -S -B src/assessment.py start p13-recovery-repeat
```

The approved StableSwap package manifest SHA-256 is `12e450e5db721324a40f6536eb6365704d6d5490b38d5e59e1d339a193a7dec2`. Specify the exact reviewed digest. The planner records the requirement catalog version and digest. Edits to covered files or to the digest-pinned catalog need a separate version and an explicitly reviewed enrollment.

## Select model engines

```powershell
& $python -I -S -B src/assessment.py models p13-settlement-repeat --module O --engine state-space --engine tlc
& $python -I -S -B src/assessment.py models p13-native-repeat --module P --engine parity
& $python -I -S -B src/assessment.py models p13-proof-repeat --module Q --engine circuit --engine gnark
& $python -I -S -B src/assessment.py models p13-layout-repeat --module C --engine nested-layout
& $python -I -S -B src/assessment.py start p13-settlement-repeat
```

TLC, native differential, gnark and nested layout are explicit selections. Missing optional runtimes are recorded as unavailable. TLC has a five-second limit per control, gnark six seconds, and the differential and compiler checks three seconds per invocation. The existing job-level CPU, memory, process, filesystem, network and artifact limits remain in place.

## Restore optional runtimes

TLC and Temurin archives are retained as project runtimes and pinned by SHA-256. Use the reviewed URLs and verify the downloads before replacing missing files in `tools/vault-runtime`.

```powershell
$runtimePaths = @(
  @{ Name='tla2tools-1.8.0.jar'; Url='https://github.com/tlaplus/tlaplus/releases/download/v1.8.0/tla2tools.jar'; Hash='28db9aefb82351b746c3d87cfab58a9c82ae704ebcc9ee7544b79e68462d6f1b' },
  @{ Name='temurin-17.0.17-jre.tar.gz'; Url='https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.17%2B10/OpenJDK17U-jre_x64_linux_hotspot_17.0.17_10.tar.gz'; Hash='1c607fb19f153b23a7d62ff980eb55cff1a7d47ce565bbc44d14947c93bd33c9' }
)
foreach ($runtime in $runtimePaths) {
    $review = "runs/$($runtime.Name).review"
    $destination = "tools/vault-runtime/$($runtime.Name)"
    if (Test-Path -LiteralPath $destination) { continue }
    Invoke-WebRequest -Uri $runtime.Url -OutFile $review
    if ((Get-FileHash -LiteralPath $review).Hash -ne $runtime.Hash) { throw 'Runtime digest mismatch' }
    Copy-Item -LiteralPath $review -Destination $destination
}
```

The gnark proof binary is already installed. To rebuild with Go 1.27.2 on Windows, run from the project root. Package downloads occur at build time through the official Go proxy and sum database. The dependency list and license notices are retained under `tools/vendor/gnark-notices`.

```powershell
$proofCache = Join-Path $PWD 'runs/gnark-build'
$proofArtifact = Join-Path $proofCache 'gnark-proof'
$env:GOPATH = $proofCache
$env:GOMODCACHE = Join-Path $proofCache 'mod'
$env:GOCACHE = Join-Path $proofCache 'cache'
$env:GOTOOLCHAIN = 'local'
$env:GOWORK = 'off'
$env:GOENV = 'off'
$env:GOPROXY = 'https://proxy.golang.org'
$env:GOSUMDB = 'sum.golang.org'
$env:GOPRIVATE = ''
$env:GONOSUMDB = ''
$env:GONOPROXY = ''
$env:CGO_ENABLED = '0'
Push-Location 'fixtures/proofs'
try {
    go mod download
    if ($LASTEXITCODE) { throw 'Dependency download failed' }
    go mod verify
    if ($LASTEXITCODE) { throw 'Dependency verification failed' }
    $env:GOPROXY = 'off'
    $env:GOOS = 'linux'
    $env:GOARCH = 'amd64'
    go build -mod=readonly -buildvcs=false -trimpath -ldflags '-s -w -buildid=' -o $proofArtifact .
    if ($LASTEXITCODE) { throw 'Proof fixture build failed' }
} finally {
    Pop-Location
}
if ((Get-FileHash -LiteralPath $proofArtifact).Hash -ne '15b514c87ad5d1503c55ab965819eef6c863537967b6c4411feefa5be792732f') { throw 'Proof binary digest mismatch' }
if (!(Test-Path -LiteralPath 'tools/vault-runtime/gnark-proof')) {
    Copy-Item -LiteralPath $proofArtifact -Destination 'tools/vault-runtime/gnark-proof'
}
```

The proof setup is created in memory for each synthetic run. Verification verdicts should reproduce. The proof byte hash is allowed to vary across runs. Circom, Go and Rust restore using the [Phase 12 runbook](PHASE12_RUNBOOK.md).

## Regression commands

```powershell
& $python -I -S -B -m unittest discover -s tests -q
& $python -I -S -B tests/test_vault.py --wsl
```
