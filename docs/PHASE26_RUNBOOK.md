# Reproduce Phase 26

Use PowerShell in the existing local project. All commands in this runbook are offline except the explicitly marked runtime download and npm restoration steps. The engine runs use the existing isolated Ubuntu-24.04 runner.

```powershell
# Run from the repository root.
$py = (Get-Command python).Source
& $py -I -S -B tools/phase26_assurance.py
& $py -I -S -B tools/phase26_inventory.py
& $py -I -S -B tools/defensive_coverage.py --markdown
& $py -X utf8 -I -S -B tools/platform_inventory.py
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```

The independent grader uses exact archived job and evidence pins. The approved setup below allows new runs and new evidence IDs. It does not replace the independently labeled archival baseline.

## Replay the five qualified profiles

The following profile names are registered in the current project. Use the registration commands on a new local project state.

```powershell
& $py -I -S -B src/assessment.py models p26-why3 --profile reserve-deduction
& $py -I -S -B src/assessment.py models p26-ortools --profile integer-reserve-routing
& $py -I -S -B src/assessment.py models p26-clippy --profile native-checked-arithmetic
& $py -I -S -B src/assessment.py models p26-quint-v2 --profile settlement-sampling
& $py -I -S -B src/assessment.py models p26-evm-state-v2 --profile evm-state-conformance
```

```powershell
foreach ($project in 'p26-why3','p26-ortools','p26-clippy','p26-quint-v2','p26-evm-state-v2') {
    $job = & $py -I -S -B src/assessment.py start $project | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or -not $job.id) { throw "Run failed to return a job for $project" }
    & $py -I -S -B src/assessment.py report $job.id
    & $py -I -S -B src/assessment.py export $job.id
}
```

The runner validates the specified runtime digests before extraction or execution. It also checks the fixed fixture digests, controls network egress, restricts input writes, clears the environment and applies aggregate memory, CPU, PID and wall limits. Cargo uses only the pinned archive components and one local path dependency. Its PID-only view exposes the sandbox's own process namespace. The observer transfers only a local state call's status, return bytes and two storage slots. [Run measurements](PHASE26_RESULTS.md) · [Rust component restore](PHASE23_RUNBOOK.md#locked-cargo-and-clippy-replay)

## Restore the new runtime bundles

The download step below uses the official archive URLs from the local lock. It writes into a new staging directory. Keep the verified Node 24.12.0, Solc, Forge and Z3 files already used by the runner. These remain pinned separately in the runner.

```powershell
$stage = [IO.Directory]::CreateDirectory((Join-Path $PWD 'runs/phase26-restore')).FullName
$lock = Get-Content -Raw -LiteralPath 'tools/locks/phase26-engines.json' | ConvertFrom-Json
$originals = @('why3.deb','ortools.whl','geth-tools.tar.gz')
foreach ($entry in $lock.releases | Where-Object filename -in $originals) {
    $file = Join-Path $stage $entry.filename
    & curl.exe --fail --silent --show-error --location --proto '=https' --output $file $entry.url
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $file).Hash.ToLowerInvariant() -ne $entry.sha256) {
        throw "Release digest mismatch for $($entry.filename)"
    }
}
$linuxStage = & wsl -d Ubuntu-24.04 --exec wslpath -a $stage
$extract = 'p=$1; mkdir "$p/why3-unpack"; dpkg-deb --fsys-tarfile "$p/why3.deb" | tar --no-same-owner --no-same-permissions -xf - -C "$p/why3-unpack" ./usr/bin/why3 ./usr/share/why3 ./usr/share/doc/why3/copyright ./usr/lib/ocaml/why3/commands/why3prove.cmxs'
& wsl -d Ubuntu-24.04 --exec /bin/sh -eu -c $extract phase26-extract $linuxStage
if ($LASTEXITCODE -ne 0) { throw 'Why3 extraction failed' }

$quint = [IO.Directory]::CreateDirectory((Join-Path $stage 'quint-npm')).FullName
Copy-Item -LiteralPath 'tools/locks/quint-node-0.35.0.json' -Destination (Join-Path $quint 'package-lock.json')
$manifest = '{"name":"defi-quint-runtime","private":true,"version":"1.0.0","dependencies":{"@informalsystems/quint":"0.35.0"}}'
[IO.File]::WriteAllText((Join-Path $quint 'package.json'),$manifest,[Text.UTF8Encoding]::new($false))
& npm.cmd --prefix $quint --cache (Join-Path $quint 'cache') --registry 'https://registry.npmjs.org/' ci --ignore-scripts --no-audit --no-fund --omit=optional
if ($LASTEXITCODE -ne 0) { throw 'Quint restore failed' }

$out = [IO.Directory]::CreateDirectory((Join-Path $stage 'runtime')).FullName
$artifacts = @('why3-1.6.0.tar.gz','ortools-flow-9.15.6755.tar.gz','quint-node-0.35.0.tar.gz','geth-evm-1.17.11')
& $py -I -S -B tools/build_phase26_bundles.py $stage $out @artifacts
if ($LASTEXITCODE -ne 0) { throw 'A packed runtime did not match the project lock' }
```

The bundles were generated with Python 3.14.2. The packaging tool verifies the packed digest before it reports success. Copy matching runtime files from the staging output into `tools/vault-runtime` when restoring missing files. Go Ethereum's initial download also passed detached signature verification against its published Linux signing fingerprint. [Release and runtime lock](../tools/locks/phase26-engines.json) · [Published signing key](https://geth.ethereum.org/downloads)
