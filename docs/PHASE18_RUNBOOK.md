# Phase 18 reproduction

Run the following PowerShell from the project root. The approved assessments and tests use the existing offline WSL queue and require no API keys. Only the optional restore section downloads public release files.

```powershell
# Run from the repository root.
$py = '.\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py)) { $py = (Get-Command python).Source }

& $py -I -S -B src/assessment.py inventory
& $py -I -S -B src/assessment.py profiles
& $py -I -S -B src/assessment.py requirements --revision 6
& $py -I -S -B src/assessment.py requirement-coverage
& $py -I -S -B src/assessment.py research-review --phase18
& $py -I -S -B src/assessment.py providers
```

## Reproduce the four named profiles

```powershell
foreach ($profile in @('evm-rounding', 'stableswap-fees', 'reserve-feasibility', 'settlement-recovery')) {
    $project = "p18-$profile"
    if ($profile -eq 'stableswap-fees') { $project = 'p18-curve-fees' }
    & $py -I -S -B src/assessment.py models $project --profile $profile
    if ($LASTEXITCODE) { throw "Cannot register $project" }
}
```

The CLI provides a read-only `models … --preview` option. Use either a named profile or explicit module and engine selectors. Keep native and Vyper package approvals attached to separate model scopes. Name and compatibility validation occur before a task is registered.

## Review and approve the pinned packages

```powershell
$hardhat = [ordered]@{
    'p18-hardhat-window' = 'c1f9bf7f01324b41376f6eb02f993062e05219f5d88e9f875f666a7ee911b00e'
    'p18-hardhat-clock-control' = '7eb80c283322da3194b3d1119d27105afea0d3c691281fb2d4989b599ab2937a'
}
foreach ($name in $hardhat.Keys) {
    & $py -I -S -B src/assessment.py plan-manifest $name --source "assessments/$name" --manifest-sha256 $hardhat[$name] --authorize-local-analysis
    if ($LASTEXITCODE) { throw "Cannot inspect $name" }
    & $py -I -S -B src/assessment.py enroll $name --source "assessments/$name" --manifest-sha256 $hardhat[$name] --authorize-local-analysis
    if ($LASTEXITCODE) { throw "Cannot enroll $name" }
}

& $py -I -S -B src/assessment.py models p18-vyper-tree --module E --engine vyper-admitted --vyper-source assessments/p18-vyper-tree --vyper-sha256 004057f506c93103f2ccc764206f0b9c659769996ad8cc8e8d4309ed0af99b06 --authorize-local-analysis
if ($LASTEXITCODE) { throw 'Cannot register Vyper sources' }

& $py -I -S -B src/assessment.py models p18-native-journal --module P --engine native-admitted --native-source assessments/p18-native-journal --native-sha256 8518a4bec7cbe7bf43491a86cf9e8efd1747f8b0eb0b2e34404a278f1158776e --authorize-local-analysis
if ($LASTEXITCODE) { throw 'Cannot register native journal' }
```

For other local packages, inspect compatibility first, create an explicit manifest, review every admitted source and specification, and supply its hash yourself. The example manifests pin their current bytes. The single Vyper ABI, Hardhat metadata schema and three-account native wire protocols define the supported interfaces.

## Run, inspect, export and grade

```powershell
$jobs = @{}
foreach ($name in @('p18-evm-rounding', 'p18-curve-fees', 'p18-reserve-feasibility',
                    'p18-settlement-recovery', 'p18-hardhat-window', 'p18-hardhat-clock-control',
                    'p18-vyper-tree', 'p18-native-journal')) {
    $job = & $py -I -S -B src/assessment.py start $name | ConvertFrom-Json
    if (!$job.id) { throw "The queue did not return a job for $name" }
    $jobs[$name] = $job.id
    $report = & $py -I -S -B src/assessment.py report $job.id | ConvertFrom-Json
    if (!$report.artifact_verified -or $report.status -ne 'completed') { throw "Inspect $($job.id)" }
    $report.engine_results | Select-Object tool, version, status, resources
    & $py -I -S -B src/assessment.py export $job.id
}

& $py -I -S -B tests/grade_phase18_clock.py $jobs['p18-hardhat-window'] $jobs['p18-hardhat-clock-control']
& $py -I -S -B src/assessment.py dashboard p18-hardhat-clock-control
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
wsl -- /bin/sh -n /mnt/d/path/to/defi-audit-framework/tools/vault_runner.sh
```

The expected independent source grade is zero findings for the clean package and one at the declared location for the seeded variant. Both packages must have six matching runtime rows and verified artifacts. Use `status PROJECT`, `start PROJECT --queue-only`, `resume JOB` and `cancel JOB` as appropriate. The saved scope and input digests bind every run.

## Restore the new optional runtimes

The current project already has these verified runtime files. To reproduce them on the documented Ubuntu 24.04 WSL environment, stage restored files under a fresh directory within `runs/`. Verify every hash before replacing any installed file. Keep the existing Phase 17 Solc, Forge, glibc and Python runtime pins.

### evmone and Semgrep CE

```powershell
$ErrorActionPreference = 'Stop'
$restore = Join-Path $PWD ('runs\p18-restore-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $restore
function Get-PinnedDownload($url, $destination, $expected) {
    Invoke-WebRequest -Uri $url -OutFile $destination
    if ((Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash -ne $expected) {
        throw "Unexpected SHA-256 for $destination"
    }
}

$evm = Join-Path $restore 'evmone.tar.gz'
Get-PinnedDownload 'https://github.com/ipsilon/evmone/releases/download/v0.26.0/evmone-0.26.0-linux-x86_64.tar.gz' $evm 'c175eef66a79898a644071b1c921f1835bc14f576992a5e08bae2afff74187f0'
tar -xzf $evm -C $restore bin/evmone lib/libevmone.so.0.26.0
if ($LASTEXITCODE) { throw 'evmone extraction failed' }

$semgrep = Join-Path $restore 'semgrep.whl'
Get-PinnedDownload 'https://files.pythonhosted.org/packages/0b/79/02f1fcff3b474a5f46d3502f51c894bf4f1d99e401061474b0bf4cb723f0/semgrep-1.189.0-cp310.cp311.cp312.cp313.cp314.cp315.py310.py311.py312.py313.py314.py315-none-manylinux_2_34_x86_64.whl' $semgrep '9e811f0c93b0ca03a3c7400aa9ba9626ff665ca077172070a0d0f97c45f88739'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$members = [ordered]@{
    'semgrep-core' = 'semgrep-core-1.189.0'
    'libs/libtree-sitter.so.0.26' = 'semgrep-libtree-sitter-0.26'
    'libs/libev.so.4' = 'semgrep-libev-4'
}
$zip = [IO.Compression.ZipFile]::OpenRead($semgrep)
try {
    foreach ($member in $members.Keys) {
        $entry = $zip.GetEntry("semgrep-1.189.0.data/purelib/semgrep/bin/$member")
        if (!$entry) { throw "Missing $member in verified wheel" }
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $restore $members[$member]))
    }
} finally { $zip.Dispose() }
```

### CurveSim

```powershell
$wheels = Get-Content -LiteralPath tools/locks/curvesim-0.5.0-wheels.json -Raw | ConvertFrom-Json
foreach ($wheel in $wheels) {
    Get-PinnedDownload $wheel.url (Join-Path $restore $wheel.filename) $wheel.sha256
}
& $py -I -S -B tools/stage_curvesim.py tools/locks/curvesim-0.5.0-wheels.json $restore (Join-Path $restore 'curvesim')
if ($LASTEXITCODE) { throw 'CurveSim closure staging failed' }
$linuxRestore = (wsl -- wslpath -a $restore).Trim()
wsl -- tar --sort=name --format=gnu --mtime=@0 --owner=0 --group=0 --numeric-owner --mode=0755 -czf "$linuxRestore/curvesim-0.5.0.tar.gz" -C $linuxRestore curvesim
if ($LASTEXITCODE) { throw 'CurveSim archive packing failed' }
```

### Check and place the verified files

```powershell
$artifacts = @(
    @('bin/evmone', 'evmone-0.26.0', '5c4979c8e4a2cfdab2245a0be0edb67a41f3f258ae57950982f7f7c5e861e051'),
    @('lib/libevmone.so.0.26.0', 'evmone-lib-0.26', 'cfed744541257cb5b004cbce26aac63af2214e24be42dab77d4e473fc595bbbd'),
    @('semgrep-core-1.189.0', 'semgrep-core-1.189.0', '08a0973339b67602aed31286d78b44106b5c55b882fc670c9af455aac1e6ee8b'),
    @('semgrep-libtree-sitter-0.26', 'semgrep-libtree-sitter-0.26', 'a644bdc6e8d268dfecfa390944649f241d14c3a75f13e219652cae5195eef8cb'),
    @('semgrep-libev-4', 'semgrep-libev-4', '45d8ade6463eb2cf75810e01f86df23745dea47398d202c3e2d16e1948ef85cd'),
    @('curvesim-0.5.0.tar.gz', 'curvesim-0.5.0.tar.gz', '4bfde6c7d9ccfefece5ab6812c12324e045fc86b7beccb2685d50991533ff688')
)
foreach ($artifact in $artifacts) {
    $path = Join-Path $restore $artifact[0]
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $artifact[2]) {
        throw "Unexpected SHA-256 for $path"
    }
}
foreach ($artifact in $artifacts) {
    Copy-Item -LiteralPath (Join-Path $restore $artifact[0]) -Destination (Join-Path 'tools/vault-runtime' $artifact[1])
}
```

Semgrep's read-only core bind keeps the existing scratch cap. The TLS library requires the public distro `ISRG_Root_X1.crt` even when analyzing local inputs. The runner verifies SHA-256 `22b557a27055b33606b6559f37703928d3e4ad79f110b407d04986e1843543d1` and keeps the job network-disabled. evmone has a three-second cap per direct invocation and six for the Forge recorder. Semgrep has six seconds per invocation and two per rule/file. CurveSim has five seconds. The usual jail-wide CPU, memory, process and artifact bounds still apply.

[Measured results](PHASE18_RESULTS.md) · [Phase 17 runtime restore](PHASE17_RUNBOOK.md) · [Candidate disposition](PHASE18_TOOL_DECISIONS.md)
