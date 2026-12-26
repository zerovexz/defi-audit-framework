# Phase 15 local verification runbook

Run the PowerShell examples from the existing project root. The enrolled scopes use the existing WSL jail and local queue. A restore may download verified free dependencies. The analysis itself is offline.

```powershell
# Run from the repository root.
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py inventory
& $python -I -S -B src/assessment.py providers
& $python -I -S -B src/assessment.py requirements --revision 2
& $python -I -S -B src/assessment.py requirements --revision 3 --module E
& $python -I -S -B src/assessment.py requirement-coverage
& $python -I -S -B src/assessment.py plan p15-index-and-funding
& $python -I -S -B src/assessment.py dashboard p15-spec-assurance --debug
& $python -I -S -B src/assessment.py research-status
& $python -I -S -B src/assessment.py research-review --phase15
& $python -I -S -B src/assessment.py research-review --phase15 --batch approval-and-execution-window
```

## Execute and inspect

```powershell
$scopes = @(
    'p15-index-and-funding', 'p15-redemption-and-rewards', 'p15-governance',
    'p15-derivative-netting', 'p15-weighted-bounds', 'p15-spec-assurance',
    'p15-scribble', 'p15-proof-framing', 'p15-receipt-restart'
)
foreach ($scope in $scopes) {
    $job = & $python -I -S -B src/assessment.py start $scope --queue-only | ConvertFrom-Json
    if ($LASTEXITCODE) { throw "Cannot queue $scope" }
    $result = & $python -I -S -B src/assessment.py resume $job.id | ConvertFrom-Json
    if ($LASTEXITCODE -or $result.status -ne 'completed') { throw "Scope $scope did not complete" }
    & $python -I -S -B src/assessment.py export $job.id
    if ($LASTEXITCODE) { throw "Cannot export $scope" }
}
```

Use `status <job>`, `report <job>`, `cancel <job>` and `resume <job>` as needed. Check `artifact_verified`, task status, and each normalized verdict in `runs/exports/<job>.json`. A completed queue job can include an incomplete engine result or a reported specification contradiction. More than one adapter can participate in a scope. Keep Scribble and TLC separate because their staged runtime archives do not fit together under the existing 256 MiB scratch budget.

|Scope|Approved package or optional engines|
|---|---|
|`p15-index-and-funding`|`assessments/p15-index-and-funding`, manifest SHA-256 `1632c616111961d403721a39742116635505102d42b6699d16cb035a0e6ece62`|
|`p15-redemption-and-rewards`|`assessments/p15-redemption-and-rewards`, `825946d4ae3c1c7f43c25059261956d22c0861e347d09be7714071da65dc2de3`|
|`p15-governance`|`assessments/p15-governance`, `279d927ad0294a754ce04a2dcf70a67264ef9e1af88dcd45faea24df457a02a6`|
|`p15-derivative-netting`|`assessments/p15-derivative-netting`, `a323bf22d71eba3efdcabbc13865930ae903c2bb3c825460f2feb5a9b36d2fb5`|
|`p15-weighted-bounds`|`assessments/p15-weighted-bounds`, `c16603246f6ae1d8d84249183037bf304a8897f7e8357281137b34370f8ebed2`|
|`p15-spec-assurance`|Module E, `spec-assurance`|
|`p15-scribble`|Module E, `scribble`|
|`p15-proof-framing`|Module Q, `gnark-framing`|
|`p15-receipt-restart`|Module O, `tlc` and `receipt-restart`|

To register again after moving the project without the local queue database, use the rows above with distinct unused scope names. Schema 4 relation documents bind the requirement library v3. Existing scopes retain their original manifest and catalog pins. The assurance module separately pins `specifications/assurance-v1.json` to `f109df769bc69b6441cbc3b67d36452e0a65a967e11cb788a1530a8ebaa9696d`.

```powershell
& $python -I -S -B src/assessment.py enroll p15-index-repeat --source assessments/p15-index-and-funding --manifest-sha256 1632c616111961d403721a39742116635505102d42b6699d16cb035a0e6ece62 --authorize-local-analysis
& $python -I -S -B src/assessment.py models p15-assurance-repeat --module E --engine spec-assurance
& $python -I -S -B src/assessment.py models p15-scribble-repeat --module E --engine scribble
& $python -I -S -B src/assessment.py models p15-proof-repeat --module Q --engine gnark-framing
& $python -I -S -B src/assessment.py models p15-restart-repeat --module O --engine tlc --engine receipt-restart
```

## Restore Scribble

The reviewed runtime uses Scribble 0.7.10, Node 24.12.0, native Solc 0.8.29 and the existing pinned Forge. Restore Node via the [Phase 14 runbook](PHASE14_RUNBOOK.md#restore-optional-runtimes), and reuse the pinned Forge binary already used by the package runner. Solc 0.8.29 is the newest Linux compiler mapped in this locked Scribble resolver. Regular package checks keep their separate compiler.

```powershell
$deps = Join-Path $PWD 'runs/scribble-build'
[void][IO.Directory]::CreateDirectory($deps)
Copy-Item -LiteralPath 'tools/locks/scribble-package-lock.json' -Destination "$deps/package-lock.json"
'{"name":"defi-local-scribble","version":"1.0.0","private":true,"dependencies":{"eth-scribble":"0.7.10"}}' |
    Set-Content -LiteralPath "$deps/package.json" -Encoding utf8NoBOM
'' | Set-Content -LiteralPath "$deps/npm-user" -Encoding utf8NoBOM
'' | Set-Content -LiteralPath "$deps/npm-global" -Encoding utf8NoBOM
Push-Location $deps
try {
    npm.cmd ci --registry=https://registry.npmjs.org/ --ignore-scripts --no-audit --no-fund --omit=dev "--cache=$deps/cache" "--userconfig=$deps/npm-user" "--globalconfig=$deps/npm-global"
    if ($LASTEXITCODE) { throw 'Scribble dependency install failed' }
} finally {
    Pop-Location
}
$solcReview = 'runs/solc-0.8.29'
Invoke-WebRequest -Uri 'https://binaries.soliditylang.org/linux-amd64/solc-linux-amd64-v0.8.29+commit.ab55807c' -OutFile $solcReview
if ((Get-FileHash -LiteralPath $solcReview).Hash -ne '18d418a40dc04d17656b1b5c8a7b35cfbab8942b51f38d005d5b59e8aa6637e0') { throw 'Solidity compiler digest mismatch' }
if (!(Test-Path -LiteralPath 'tools/vault-runtime/solc-0.8.29')) {
    Copy-Item -LiteralPath $solcReview -Destination 'tools/vault-runtime/solc-0.8.29'
}
```

From the same project in Ubuntu 24.04 WSL, package the module tree from the Windows install. Check the digest before restoring a missing archive. Mode information affects the archive. Use the same Windows-backed volume and WSL tar tool as the original build.

```sh
set -eu
tar --sort=name --format=gnu --mtime='UTC 1970-01-01' --owner=0 --group=0 --numeric-owner \
    --exclude=node_modules/.bin --exclude=node_modules/.package-lock.json \
    -C runs/scribble-build -czf runs/scribble-0.7.10.tar.gz node_modules
printf '%s  %s\n' 5769e4cefa13e61044a82c4402a18f8f0abc1b1948ab9fc255c52f0d8f58ddeb \
    runs/scribble-0.7.10.tar.gz | sha256sum --check
test ! -e tools/vault-runtime/scribble-0.7.10.tar.gz
cp runs/scribble-0.7.10.tar.gz tools/vault-runtime/
```

The archive is about 21 MB compressed and 65 MiB expanded. The runner stages the pinned Node and Solc, binds only the verified Forge executable and permits scratch writes for instrumentation and replay. It checks generated source and instrumentation metadata before invoking Forge. Instrumentation and replay each have a six-second timeout and the existing queue and jail limits still apply. [Scribble source](https://github.com/ConsenSysDiligence/scribble/tree/8fef54864fa77527825714eab26d50b7823be4fa) · [npm package](https://registry.npmjs.org/eth-scribble/0.7.10)

## Restore Groth16 framing and existing prerequisites

Use Go 1.27.2 in a separate PowerShell session from the project root. Dependency restoration uses the official Go proxy and sum database. The actual build uses the checked local modules with the proxy disabled.

```powershell
$proofCache = Join-Path $PWD 'runs/gnark-framing-build'
$proofArtifact = Join-Path $proofCache 'gnark-framing'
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
Push-Location 'fixtures/proof-framing'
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
if ((Get-FileHash -LiteralPath $proofArtifact).Hash -ne '76bff529e83fd28155760d0aeea9fbd5c0c55d76a6f5d0c6d19eb8f8a203d695') { throw 'Proof binary digest mismatch' }
if (!(Test-Path -LiteralPath 'tools/vault-runtime/gnark-framing')) {
    Copy-Item -LiteralPath $proofArtifact -Destination 'tools/vault-runtime/gnark-framing'
}
```

The ephemeral proof bytes vary by run. Verify the six verdicts. The specification assurance uses the existing Z3 and cvc5 pins, receipt restart uses the existing isolated Python runner, and TLC uses the existing Java and TLC pins. [Earlier solver and native restores](PHASE12_RUNBOOK.md) · [TLC restore](PHASE13_RUNBOOK.md)

## Repeat the regression suites

```powershell
& $python -I -S -B -m unittest discover -s tests -q
& $python -I -S -B tests/test_vault.py --wsl
```

For separate benchmark adjudication, execute `p10-lending` and use its independently registered key only with `evaluate`. Keep expected labels outside the executing assessment. [Exact benchmark commands](PHASE10_RUNBOOK.md)
