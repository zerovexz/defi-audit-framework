# Phase 17 local reproduction commands

Use PowerShell from the project root. Every assessment below uses the existing offline WSL queue and requires no API credentials. Restore commands contact only the public dependency registries listed below.

```powershell
# Run from the repository root.
$py = '.\.venv\Scripts\python.exe'
& $py -I -S -B src/assessment.py inventory
& $py -I -S -B src/assessment.py workstreams
& $py -I -S -B src/assessment.py requirements --revision 5
& $py -I -S -B src/assessment.py requirement-coverage
& $py -I -S -B src/assessment.py research-review --phase17
& $py -I -S -B src/assessment.py providers
```

## Inspect and approve a package

Native schema 1 admits a single `native-assessment.json` under an approved `assessments/` or `fixtures/` directory. The supplied hash covers the manifest and all scenario data. The only wire profile is `three-account-u64`, with one named unit, up to 12 scenarios, three unsigned 64-bit opening balances per scenario, a Boolean commit flag and up to eight debit/credit/units triples. Go and Rust receive only their established wire format. The exact Python prefix model calculates expected results separately. The shell, directory tree and build scripts are outside the admitted inputs.

The Vyper profile admits a single manifest and a digest-approved import-free `.vy` file. Vyper 0.4.3 compiles the source against the fixed `share-preview-v1` profile, and Forge executes the resulting creation bytecode using the approved independent observers. The caller must review the assumptions before selecting either package. Both manifests are revalidated at enrollment and execution. Preview constructs the same scope without saving a registration.

```powershell
& $py -I -S -B src/assessment.py models p17-native-preview --module P --engine native-admitted --native-source assessments/p17-native/liability-journal --native-sha256 49b9de92e23b9272733ffe31bb4f340db0438a81cc7c9804b1a52ed157b8e64a --authorize-local-analysis --preview
& $py -I -S -B src/assessment.py models p17-vyper-preview-only --module E --engine vyper-admitted --vyper-source assessments/p17-vyper-preview-v2 --vyper-sha256 c9d30a076eceef041bdea03271ddeddf16748f4e6996f84e21c563aec541cd36 --authorize-local-analysis --preview
& $py -I -S -B src/assessment.py plan-manifest p17-quote-preview --source assessments/p17-quote-credit --manifest-sha256 7518f528882130283939a5d7605c44cea68b212de2df315f1e6d4851a314ca3c --authorize-local-analysis
```

For a fresh registration use a distinct name and remove `--preview` for native/Vyper, or replace `plan-manifest` with `enroll` for Solidity. The files are already enrolled in the working project.

|Scope|Manifest or engine selection|
|---|---|
|`p17-liability-journal`|`assessments/p17-native/liability-journal`, SHA-256 `49b9de92e23b9272733ffe31bb4f340db0438a81cc7c9804b1a52ed157b8e64a`|
|`p17-reserve-rollover`|`assessments/p17-native/reserve-rollover`, SHA-256 `cd44125dfafb5334103d929a32b6a3d9f423d2fe9ccdfafa515282f8b4459f3e`|
|`p17-vyper-preview-v2`|`assessments/p17-vyper-preview-v2`, SHA-256 `c9d30a076eceef041bdea03271ddeddf16748f4e6996f84e21c563aec541cd36`|
|`p17-vyper-rounding-control-v2`|`assessments/p17-vyper-rounding-control-v2`, SHA-256 `ba07a94fbe8d2bef707349e0b54c970bd11a9473e1bb603cf593dd93588c488a`. Dedicated failing development control.|
|`p17-quote-credit`|`assessments/p17-quote-credit`, SHA-256 `7518f528882130283939a5d7605c44cea68b212de2df315f1e6d4851a314ca3c`|
|`p17-external-proof`|`models <new-name> --module Q --engine reference-proof --engine gnark-framing`|
|`p17-reserve-feasibility`|`models <new-name> --module I --engine scipy --engine stress`|
|`p17-bytecode-equivalence`|`models <new-name> --module E --engine hevm --engine spec-assurance`|

```powershell
$scopes = @('p17-liability-journal', 'p17-reserve-rollover', 'p17-vyper-preview-v2',
    'p17-quote-credit', 'p17-external-proof', 'p17-reserve-feasibility', 'p17-bytecode-equivalence')
foreach ($scope in $scopes) {
    $job = & $py -I -S -B src/assessment.py start $scope --queue-only | ConvertFrom-Json
    if ($LASTEXITCODE -or !$job.id) { throw "Cannot admit $scope" }
    $run = & $py -I -S -B src/assessment.py resume $job.id | ConvertFrom-Json
    if ($LASTEXITCODE -or $run.status -ne 'completed') { throw "Incomplete run $scope" }
    $export = & $py -I -S -B src/assessment.py export $job.id | ConvertFrom-Json
    if ($LASTEXITCODE -or !$export.artifact_verified) { throw "Unverified export $scope" }
    $export
}
```

A single job can combine the external proof verifier and gnark framing, or SciPy and the existing stress model. SciPy's expanded wheel closure requires a separate job from Java, Vyper, and Scribble. The two custom admission profiles are placed in separate scopes, so each explicit manifest approval is unambiguous. Engine timeouts are three seconds per native invocation, four seconds for external proof verification, eight seconds for SciPy, and six seconds for each Vyper step. Existing job and jail caps remain in place.

## Reproduce the separate development adjudication

The expected source-level failure is recorded as a verified failed task. For a fresh grading run use `start p17-vyper-preview-v2` and `start p17-vyper-rounding-control-v2` to obtain distinct new job IDs. An exit code other than zero is expected for the second scope because the Forge recorder observes arithmetic disagreements. The artifact and status must still satisfy the checks below. The example uses the two published job IDs.

```powershell
$labels = Get-Content -LiteralPath 'tests/labels/p17-vyper-controls.json' -Raw | ConvertFrom-Json -AsHashtable
foreach ($id in @('e5a17cbcd0384001b42249739b18da77', '7cd109c1ebd44669aa716d4d93ffe1da')) {
    $r = & $py -I -S -B src/assessment.py report $id | ConvertFrom-Json
    if ($LASTEXITCODE -or !$r.artifact_verified) { throw "Unverified evidence $id" }
    $label = @($labels.cases | Where-Object manifest_sha256 -Eq $r.scope.vyper_package.sha256)
    $engine = @($r.engine_results | Where-Object tool -Eq 'vyper-admitted')
    $controls = @($engine.measurements.checks | Where-Object property -Eq 'E16-VYPER-SHARE-PREVIEW')
    if ($label.Count -ne 1 -or $engine.Count -ne 1 -or $controls.Count -ne 6) { throw "Incomplete control $id" }
    $failures = @($controls | Where-Object matched -Eq $false | ForEach-Object control | Sort-Object)
    $expected = @($label.expected_failed_tests | Sort-Object)
    if (($failures -join '|') -ne ($expected -join '|')) { throw "Unexpected source behavior $id" }
    "$id matched its separate label"
}
```

## Restore the pinned SciPy and NumPy distributions

The upstream wheels support CPython 3.12 and Linux x86-64. OpenBLAS, OpenMP and HiGHS are restricted to one worker thread for this profile. Most users can run directly with the verified installed archive.

```powershell
$restore = Join-Path $PWD 'runs/scipy-restore'
$wheelhouse = Join-Path $restore 'wheels'
[void][IO.Directory]::CreateDirectory($wheelhouse)
$lock = 'tools/locks/scipy-1.16.3-wheels.json'
$entries = Get-Content -LiteralPath $lock -Raw | ConvertFrom-Json
foreach ($item in $entries) {
    if (([Uri]$item.url).Scheme -ne 'https' -or ([Uri]$item.url).Host -ne 'files.pythonhosted.org') {
        throw 'Unexpected wheel source'
    }
    $wheel = Join-Path $wheelhouse $item.filename
    Invoke-WebRequest -Uri $item.url -OutFile $wheel
    if ((Get-FileHash -LiteralPath $wheel).Hash -ne $item.sha256) { throw 'Wheel digest mismatch' }
}
& $py -I -S -B tools/vyper_runtime.py $lock $wheelhouse (Join-Path $restore 'scipy') --max-expanded-mib 192
if ($LASTEXITCODE) { throw 'Wheel staging failed' }
```

From this project root on Ubuntu 24.04 WSL, package the verified wheel tree.

```sh
set -eu
tar --sort=name --format=gnu --mtime='@0' --owner=0 --group=0 --numeric-owner --mode='u=rwX,go=rX' \
    -C runs/scipy-restore -czf runs/scipy-restore/scipy-1.16.3.tar.gz scipy
printf '%s  %s\n' 42ce5547bf2239d8ebf507547d9ef6cd82ea4ee1277f1125f9cca015e1eb0dd2 \
    runs/scipy-restore/scipy-1.16.3.tar.gz | sha256sum --check
test ! -e tools/vault-runtime/scipy-1.16.3.tar.gz
cp runs/scipy-restore/scipy-1.16.3.tar.gz tools/vault-runtime/
```

The archive is about 51.6 MB compressed and the raw wheel contents total 176.2 MB. The existing 256 MiB scratch budget is unchanged. Upstream license files remain inside the archived wheels. [SciPy release files](https://pypi.org/project/scipy/1.16.3/) · [NumPy release files](https://pypi.org/project/numpy/2.2.6/)

## Restore the external Groth16 verifier

The input files and key identities are documented in the [reference fixture](../fixtures/reference-proof/README.md). Restore the optional executable with Go 1.27.2 in a separate PowerShell session. The pinned module lock and the Go checksum database validate the dependency closure. The compile step itself uses only the verified local cache.

```powershell
$cache = Join-Path $PWD 'runs/reference-proof-restore'
$binary = Join-Path $cache 'reference-proof'
$env:GOPATH = $cache
$env:GOMODCACHE = Join-Path $cache 'mod'
$env:GOCACHE = Join-Path $cache 'cache'
$env:GOTOOLCHAIN = 'local'
$env:GOWORK = 'off'
$env:GOENV = 'off'
$env:GOPROXY = 'https://proxy.golang.org'
$env:GOSUMDB = 'sum.golang.org'
$env:GOPRIVATE = ''
$env:GONOSUMDB = ''
$env:GONOPROXY = ''
Push-Location 'fixtures/reference-proof'
try {
    go mod download
    if ($LASTEXITCODE) { throw 'Dependency download failed' }
    go mod verify
    if ($LASTEXITCODE) { throw 'Dependency verification failed' }
    $env:GOPROXY = 'off'
    $env:CGO_ENABLED = '0'
    $env:GOOS = 'linux'
    $env:GOARCH = 'amd64'
    go build -mod=readonly -buildvcs=false -trimpath -ldflags '-s -w -buildid=' -o $binary .
    if ($LASTEXITCODE) { throw 'External proof verifier build failed' }
} finally {
    Pop-Location
}
if ((Get-FileHash -LiteralPath $binary).Hash -ne '2d11e7d80cbbb9653e95414460e79e732bed0546da112445d4682503367587dc') {
    throw 'External proof verifier digest mismatch'
}
if (!(Test-Path -LiteralPath 'tools/vault-runtime/reference-proof')) {
    Copy-Item -LiteralPath $binary -Destination 'tools/vault-runtime/reference-proof'
}
```

The earlier [native processors](PHASE14_RUNBOOK.md#restore-optional-runtimes), [Vyper wheel closure](PHASE16_RUNBOOK.md#restore-vyper-043), and [gnark framing executable](PHASE15_RUNBOOK.md#restore-groth16-framing-and-existing-prerequisites) retain their runtime pins.

## Restore hevm 0.58.0

The official Linux x86-64 binary is statically linked and uses the project's existing Z3 runtime. The launcher limits the Haskell runtime to one capability and maps hevm's one approved solver request to a Z3 subprocess with a two-second CPU limit and a 1 GiB address-space limit. The wrapper does not interpret shell code. The adapter limits each of the two equivalence calls to five seconds.

```powershell
$hevm = 'runs/hevm-0.58.0'
Invoke-WebRequest -Uri 'https://github.com/argotorg/hevm/releases/download/release/0.58.0/hevm-x86_64-linux' -OutFile $hevm
if ((Get-FileHash -LiteralPath $hevm).Hash -ne '7d6da60cfaa5cfe326cef8e4dffc1fb66595c60a325d86921f393bbf5cea275c') {
    throw 'hevm release digest mismatch'
}
if (!(Test-Path -LiteralPath 'tools/vault-runtime/hevm-0.58.0')) {
    Copy-Item -LiteralPath $hevm -Destination 'tools/vault-runtime/hevm-0.58.0'
}
```

[Official release](https://github.com/argotorg/hevm/releases/tag/release/0.58.0) · [Equivalence scope](https://hevm.dev/equivalence.html)

## Run both regression suites

```powershell
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```
