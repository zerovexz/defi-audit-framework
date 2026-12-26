# Phase 14 local assessment commands

Run from the existing project root in PowerShell. All queued checks run offline with the preexisting WSL jail and require zero provider credentials.

```powershell
# Run from the repository root.
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py inventory
& $python -I -S -B src/assessment.py requirements --module B
& $python -I -S -B src/assessment.py requirement-coverage
& $python -I -S -B src/assessment.py research-status
& $python -I -S -B src/assessment.py research-review --batch rebasing-and-liability
& $python -I -S -B src/assessment.py plan p14-proxy-migration
& $python -I -S -B src/assessment.py dashboard p14-proxy-migration --debug
```

Use the enrolled scopes below for the measured packages and model runs. Use `start <scope> --queue-only` to queue a job, `resume <job>` to execute it, or `start <scope>` to execute immediately. `status <job>`, `cancel <job>`, `report <job>` and `export <job>` work with the same queue.

|Enrolled scope|Digest or selection|
|---|---|
|`p14-token-delivery`|`b8af065c3217d8714fad2e57d0c0d8c9d00e542b94d40dedb58bc6d65fad32cb`|
|`p14-proxy-migration`|`2f5f6a5f0c63beb26e8c795dd45d896a6a04b43073a684fa47481ebeae0d07b6`|
|`p14-credit-verified`|`a860716131b32591a558e4bef294182fdda8017462298ee3bb332f4d016878ed` for `assessments/p14-credit-waterfall`|
|`p14-range-accounting`|`9a450a1415faea7cf2f2d4dd6f2047717de8362c48a3a6732f629cc7f81add02`|
|`p14-native-batch`|`--module P --engine native-batch`|
|`p14-receipt-recovery`|`--module O --engine tlc --engine receipt-replay`|

```powershell
$job = & $python -I -S -B src/assessment.py start p14-proxy-migration --queue-only | ConvertFrom-Json
& $python -I -S -B src/assessment.py resume $job.id
& $python -I -S -B src/assessment.py report $job.id
& $python -I -S -B src/assessment.py export $job.id
& $python -I -S -B src/assessment.py enroll p14-range-repeat --source assessments/p14-range-accounting --manifest-sha256 9a450a1415faea7cf2f2d4dd6f2047717de8362c48a3a6732f629cc7f81add02 --authorize-local-analysis
& $python -I -S -B src/assessment.py models p14-native-repeat --module P --engine native-batch
& $python -I -S -B src/assessment.py start p14-native-repeat
```

Version 3 relation files explicitly bind checks to version 2 of the requirement library. The package digest and library digest are both verified. A version 3 package manifest can additionally select the approved storage layout profile. Its baseline, candidate and negative-control entries must be distinct contracts from digest-pinned source files. It can select the optional Upgrades Core method. Project-specific assumptions and expected relations require review before enrollment. Version 1 and 2 specifications remain accepted. The initial credit scope retains its saved evidence and original manifest digest for provenance. Use `p14-credit-verified` to replay the corrected reference. Its Solidity source and recorder are identical to the first run.

## Reproduce the archive review

`research-review` reads only allowlisted technical archive files whose hashes match the existing intake registry. It examines declared line windows, emits safe topic counts and joins reviewed requirement anchors to attributed primary sources. The collection in `research/defensive_review_batches.json` is persistent and repeatable. `research-status` shows the saved Phase 14 reconciliation and earlier intake records. For new batches use existing anchors, bounded line intervals and known requirement IDs. The project keeps the raw archive and label material outside the execution and provider paths.

```powershell
& $python -I -S -B src/assessment.py research-review
& $python -I -S -B src/assessment.py research-review --batch layout-and-readiness
```

## Restore optional runtimes

Node and the Upgrades Core closure are installed within the project. Verify the official Node Linux archive before restoring it.

```powershell
$nodeReview = 'runs/node-v24.12.0-linux-x64.tar.xz'
Invoke-WebRequest -Uri 'https://nodejs.org/dist/v24.12.0/node-v24.12.0-linux-x64.tar.xz' -OutFile $nodeReview
if ((Get-FileHash -LiteralPath $nodeReview).Hash -ne 'bdebee276e58d0ef5448f3d5ac12c67daa963dd5e0a9bb621a53d1cefbc852fd') { throw 'Node archive digest mismatch' }
if (!(Test-Path -LiteralPath 'tools/vault-runtime/node-v24.12.0-linux-x64.tar.xz')) {
    Copy-Item -LiteralPath $nodeReview -Destination 'tools/vault-runtime/node-v24.12.0-linux-x64.tar.xz'
}
```

To reconstruct the reviewed module closure, use a project-local build directory and the retained lock from `tools/locks/upgrades-core-package-lock.json`. The registry entries have integrity checks in the lock. The package install runs with scripts disabled.

```powershell
$deps = Join-Path $PWD 'runs/upgrades-core-build'
[void][IO.Directory]::CreateDirectory($deps)
Copy-Item -LiteralPath 'tools/locks/upgrades-core-package-lock.json' -Destination "$deps/package-lock.json"
'{"name":"defi-local-upgrade-check","version":"1.0.0","private":true,"dependencies":{"@openzeppelin/upgrades-core":"1.48.0"}}' |
    Set-Content -LiteralPath "$deps/package.json" -Encoding utf8NoBOM
'' | Set-Content -LiteralPath "$deps/npm-user" -Encoding utf8NoBOM
'' | Set-Content -LiteralPath "$deps/npm-global" -Encoding utf8NoBOM
Push-Location $deps
try {
    npm.cmd ci --registry=https://registry.npmjs.org/ --ignore-scripts --no-audit --no-fund --omit=dev "--cache=$deps/cache" "--userconfig=$deps/npm-user" "--globalconfig=$deps/npm-global"
    if ($LASTEXITCODE) { throw 'Upgrades dependency install failed' }
} finally {
    Pop-Location
}
```

From the project root in Ubuntu 24.04 WSL, package and verify the closure before restoring a missing runtime archive.

```sh
set -eu
tar --sort=name --format=gnu --mtime='UTC 1970-01-01' --owner=0 --group=0 --numeric-owner \
    --exclude=node_modules/.bin --exclude=node_modules/.package-lock.json \
    -C runs/upgrades-core-build -czf runs/upgrades-core-1.48.0.tar.gz node_modules
printf '%s  %s\n' 692dccf57740efbb370d448b0b67b4b4e48dd8ccf6f882dc6d754181eb238f7a \
    runs/upgrades-core-1.48.0.tar.gz | sha256sum --check
test ! -e tools/vault-runtime/upgrades-core-1.48.0.tar.gz
cp runs/upgrades-core-1.48.0.tar.gz tools/vault-runtime/
```

Native binaries are already installed. Use Go 1.27.2 and Rust 1.92.0 with the [reviewed compiler and musl inputs](PHASE12_RUNBOOK.md). From the project root on Windows, rebuild the Go control using only the standard library.

```powershell
$env:GOTOOLCHAIN = 'local'
$env:GOENV = 'off'
$env:GOWORK = 'off'
$env:GOPROXY = 'off'
$env:GO111MODULE = 'off'
$env:CGO_ENABLED = '0'
$env:GOOS = 'linux'
$env:GOARCH = 'amd64'
$env:GOCACHE = Join-Path $PWD 'runs/native-build-cache'
Push-Location 'fixtures/native-batch'
try {
    go build -buildvcs=false -trimpath -ldflags '-s -w -buildid=' -o '../../runs/native-batch-go' ledger.go
    if ($LASTEXITCODE) { throw 'Go batch build failed' }
} finally {
    Pop-Location
}
Get-FileHash -LiteralPath 'runs/native-batch-go'
```

From `fixtures/native-batch` in WSL, use the same Rust compiler, musl sysroot and linker paths from the Phase 12 runbook.

```sh
"$rustc" --edition=2021 --target "$target" --sysroot "$sysroot" -C linker="$linker" -C linker-flavor=ld.lld \
    -C opt-level=2 -C strip=symbols ledger.rs -o ../../runs/native-batch-rust
sha256sum ../../runs/native-batch-rust
```

|Artifact|Runtime pin SHA-256|
|---|---|
|`native-batch-go`|`444d4e56025f51562f2a7536a897324b701b9c129b1e37b66f8ddc9036b368f0`|
|`native-batch-rust`|`71781eacba46a55e7fd5dc8e2dcc804fd8bec635faa6c4d0ee3e8fe21ddf100c`|

Compare these pins before restoring a missing executable as `tools/vault-runtime/<artifact>`. The receipt replay uses the already installed isolated Python runtime. Circom, gnark and TLC recovery commands remain in the [Phase 12](PHASE12_RUNBOOK.md) and [Phase 13 runbooks](PHASE13_RUNBOOK.md).

## Regression commands

```powershell
& $python -I -S -B -m unittest discover -s tests -q
& $python -I -S -B tests/test_vault.py --wsl
```

The package compiler layout call has a three-second timeout and Upgrades Core four seconds. The native programs have three seconds per invocation and the two receipt processes two seconds each. Host and WSL containment budgets remain unchanged.
