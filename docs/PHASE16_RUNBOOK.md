# Phase 16 local implementation runbook

Run these commands in PowerShell from the project root. Queue jobs use the existing offline WSL jail and local synthetic inputs. Restore downloads use public dependency registries and need no provider credentials.

```powershell
# Run from the repository root.
$py = '.\.venv\Scripts\python.exe'
& $py -I -S -B src/assessment.py inventory
& $py -I -S -B src/assessment.py workstreams
& $py -I -S -B src/assessment.py requirement-coverage
& $py -I -S -B src/assessment.py requirements --revision 4
& $py -I -S -B src/assessment.py research-review --phase16
& $py -I -S -B src/assessment.py research-status
& $py -I -S -B src/assessment.py providers
```

## Plan and reproduce

A new approved Solidity package can use the existing digest-pinned manifest route with a declared source root, supplied import closure, supported compiler and optional recorder. Preview validates the manifest and files before registration. It reads no credentials and starts no analysis. Use `enroll` with the same arguments when ready to create an approved scope.

```powershell
& $py -I -S -B src/assessment.py plan-manifest p16-oracle-preview --source assessments/p16-oracle-policy --manifest-sha256 a17002f9eefd7f8458f6b54d69312633c951afc266691c47363313ca087b2fea --authorize-local-analysis
& $py -I -S -B src/assessment.py plan p16-oracle-policy
& $py -I -S -B src/assessment.py dashboard p16-vyper --debug
& $py -I -S -B src/assessment.py dashboard p16-alloy --debug
```

The measured scopes are already enrolled. The table gives enrollment inputs for a new checkout or repeat under distinct scope names.

|Scope|Approved enrollment|
|---|---|
|`p16-oracle-policy`|`assessments/p16-oracle-policy`, SHA-256 `a17002f9eefd7f8458f6b54d69312633c951afc266691c47363313ca087b2fea`|
|`p16-governance-expiry`|`assessments/p16-governance-expiry`, SHA-256 `0336319ed0996a7f9001f866951b8ac7dea4dbb101ca68a7e71a61bb29d5765e`|
|`p16-domain-epoch`|`assessments/p16-domain-epoch`, SHA-256 `488f015c1c15add3681086818f8d285469efd3ac0d5f7b7f058d927ea4287a90`|
|`p16-vyper`|`models <new-name> --module E --engine vyper`|
|`p16-alloy`|`models <new-name> --module O --engine alloy`|

```powershell
$scopes = @('p16-oracle-policy', 'p16-governance-expiry', 'p16-domain-epoch', 'p16-vyper', 'p16-alloy')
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

The combined settlement scope has its own verified export. To enroll a fresh copy under a distinct name, select the three methods explicitly.

```powershell
& $py -I -S -B src/assessment.py models p16-settlement-repeat --module O --engine tlc --engine alloy --engine receipt-restart
& $py -I -S -B src/assessment.py start p16-settlement-repeat
```

Use `status <job>`, `report <job>`, `cancel <job>` and `resume <job>` for individual jobs. Each export retains verdicts, normalized methods, resource measures and the bound input scope. The workstream report describes live local registry and evidence state without running those engines.

Relations schema 5 is available for packages binding catalog v4. The three Phase 16 Solidity scopes keep their explicitly admitted schema 4/v3 relation bindings. The v4 coverage view links their original recorded rows to the same requirement IDs. Phase 15 screens and earlier catalogs can still be selected using `research-review --phase15` and `requirements --revision 3`.

## Restore Vyper 0.4.3

The official Linux standalone executable reports 0.4.3 but exceeds the jail's 256 KiB output file limit during PyInstaller extraction. The qualified path loads the official Python wheels directly in the existing chroot. These are eight fixed CPython 3.12/Linux x86-64 or platform-independent wheels, pinned to their published PyPI SHA-256. The adapter runs Python with `-I -S -B`, rejects incompatible ABI/bytecode, and deploys validated creation code in an isolated offline Forge recorder.

Restore into a new directory. No pip configuration, installed package scripts or system Python changes are needed.

```powershell
$restore = Join-Path $PWD 'runs/vyper-restore'
$wheelhouse = Join-Path $restore 'wheels'
[void][IO.Directory]::CreateDirectory($wheelhouse)
$lock = 'tools/locks/vyper-0.4.3-wheels.json'
$entries = Get-Content -LiteralPath $lock -Raw | ConvertFrom-Json
foreach ($item in $entries) {
    if (([Uri]$item.url).Scheme -ne 'https' -or ([Uri]$item.url).Host -ne 'files.pythonhosted.org') {
        throw 'Unexpected wheel source'
    }
    $wheel = Join-Path $wheelhouse $item.filename
    Invoke-WebRequest -Uri $item.url -OutFile $wheel
    if ((Get-FileHash -LiteralPath $wheel).Hash -ne $item.sha256) { throw 'Wheel digest mismatch' }
}
& $py -I -S -B tools/vyper_runtime.py $lock $wheelhouse (Join-Path $restore 'vyper')
if ($LASTEXITCODE) { throw 'Wheel staging failed' }
```

From this project root in Ubuntu 24.04 WSL, package the wheel tree using fixed headers, paths and permissions. Verify the archive before reinstalling.

```sh
set -eu
tar --sort=name --format=gnu --mtime='@0' --owner=0 --group=0 --numeric-owner \
    --mode='u=rwX,go=rX' -C runs/vyper-restore -czf runs/vyper-restore/vyper-0.4.3.tar.gz vyper
printf '%s  %s\n' e8bc4d971400f6b73b8f495bda956a7ee27d386f3034124de3c31d8eecc05df2 \
    runs/vyper-restore/vyper-0.4.3.tar.gz | sha256sum --check
test ! -e tools/vault-runtime/vyper-0.4.3.tar.gz
cp runs/vyper-restore/vyper-0.4.3.tar.gz tools/vault-runtime/
```

Vyper compile, type control and Forge execution each have a six-second timeout and share the existing job caps. The closed compiler profile targets Cancun and the recorder uses pinned Solc 0.8.30. The verified program applies a three-input uint128-bounded preview policy with no ERC-4626 compliance claim. [Vyper release](https://github.com/vyperlang/vyper/releases/tag/v0.4.3) · [PyPI distribution](https://pypi.org/project/vyper/0.4.3/)

## Restore Alloy 6.2.0

The pinned runtime uses Maven Central's build. The similarly named GitHub release JAR has a different digest. Keep the existing Temurin 17.0.17 JRE pin. The adapter runs the Alloy command with pure Java SAT4J and the pinned model. The adapter disables discovery of the optional native binaries using the Maven artifact's JVM properties. The one solver task has an eight-second timeout.

```powershell
$maven = 'https://repo.maven.apache.org/maven2/org/alloytools/org.alloytools.alloy.dist/6.2.0/org.alloytools.alloy.dist-6.2.0.jar'
$jar = 'runs/alloy-6.2.0.jar'
Invoke-WebRequest -Uri $maven -OutFile $jar
if ((Get-FileHash -LiteralPath $jar).Hash -ne '6037cbeee0e8423c1c468447ed10f5fcf2f2743a2ffc39cb1c81f2905c0fdb9d') {
    throw 'Alloy distribution digest mismatch'
}
if (!(Test-Path -LiteralPath 'tools/vault-runtime/alloy-6.2.0.jar')) {
    Copy-Item -LiteralPath $jar -Destination 'tools/vault-runtime/alloy-6.2.0.jar'
}
```

Alloy and TLC can use one shared staged JRE. Keep either Java tool in a separate scope from Vyper and Scribble. Keep Vyper separate from Scribble. The selection guard preserves the preexisting 256 MiB scratch and 21-second launcher budget. [Pinned JRE restoration](PHASE13_RUNBOOK.md) · [Alloy Maven distribution](https://central.sonatype.com/artifact/org.alloytools/org.alloytools.alloy.dist/6.2.0)

## Regression

```powershell
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```
