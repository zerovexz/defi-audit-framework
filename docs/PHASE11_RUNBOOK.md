# Phase 11 local verification

The `p11-baseline` model assessment is already enrolled. Run these commands from the existing project root in PowerShell.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py specifications
& $python -I -S -B src/assessment.py inventory
& $python -I -S -B src/assessment.py dashboard p11-baseline --debug
$job = & $python -I -S -B src/assessment.py start p11-baseline --queue-only | ConvertFrom-Json
& $python -I -S -B src/assessment.py resume $job.id
& $python -I -S -B src/assessment.py report $job.id
& $python -I -S -B src/assessment.py export $job.id
```

`status <job>` and `cancel <job>` use the existing queue. The dashboard displays a saved view of task progress, selected modules, available runtimes, missing dependency names and accumulated model evidence. Debug output exposes bounded tool diagnostics and version metadata. No provider credentials are needed.

## Select modules and engines

`models <unused-project>` enables the full pinned catalog. Repeated `--module <A–R>` arguments select a subset. Without an explicit `--engine`, compatible optional engines are selected. Use repeated `--engine` options to narrow the selection or `--engine none` for reference-only execution. C requires `layout` for compiler evidence. Unknown or incompatible combinations are rejected before execution. A selected missing runtime is visible as unavailable in the report.

```powershell
& $python -I -S -B src/assessment.py models oracle-only --module H --engine none
& $python -I -S -B src/assessment.py start oracle-only
& $python -I -S -B src/assessment.py models conservation --module N --module O --engine z3 --engine cvc5
& $python -I -S -B src/assessment.py start conservation
& $python -I -S -B src/assessment.py start p11-token-compat
& $python -I -S -B src/assessment.py knowledge 'chainlink sequencer outage freshness'
```

`specifications/local-models-v1.json` is the hash-pinned source of the model properties, versions, assumptions and paired calibration inputs. Compiler-backed C uses a separate pinned Solidity fixture. The suite stages only project-owned data and reviewed local adapters. Model runs use the same WSL process, mount, memory, PID, CPU, filesystem and network constraints as the existing Solidity runner. Per-solver queries time out at two seconds. Compiler and Go invocations time out at three seconds. Solver timeouts and unknown outcomes remain incomplete. Only definitive SAT/UNSAT disagreements are reported as disagreements.

## Runtime provenance and installation

The D: project already contains the pinned adapters. The launcher checks each selected binary or wheel before execution. For recovery, use these exact upstream releases and compare the artifacts to the hashes in `tools/vault_runner.sh`.

|Runtime|Source and integrity|
|---|---|
|cvc5 1.5.0|[Official Linux x86-64 libcxx static archive](https://github.com/cvc5/cvc5/releases/tag/cvc5-1.5.0), archive SHA-256 `f6398f5dbecf54ecbd5d0969e46809ad807d2d17c60f5652fbd4e13aac731d42`. Extract only `bin/cvc5` as `tools/vault-runtime/cvc5-1.5.0`. Keep the bundled notices.|
|SimPy 4.1.1|[Official MIT wheel](https://pypi.org/project/simpy/4.1.1/), SHA-256 `7c5ae380240fd2238671160e4830956f8055830a8317edf5c05e495b3823cd88`. Store the wheel as `tools/vault-runtime/simpy-4.1.1.whl`. No dependencies were installed globally.|
|Go native fixture|Built with Go 1.27.2 for Linux amd64 from `fixtures/native-accounting/main.go` using the standard library only. Binary SHA-256 `6138d5d0b49fd7c86ed18afd0c121eafb823b68f3ff04258ca937aa5d83e4fe4`.|
|Solc and Z3|Existing pinned runtimes. Storage fixtures request `storageLayout` with the import callback disabled. Solver inputs are fixed integer obligations without access to package code or blockchain state.|

Use an existing project-local build directory for the Go cache and output. Example PowerShell commands from the project root.

```powershell
$env:GOCACHE = Join-Path $PWD 'runs/go-cache'
$env:GOTOOLCHAIN = 'local'
$env:GOPROXY = 'off'
$env:GO111MODULE = 'off'
$env:GOENV = 'off'
$env:CGO_ENABLED = '0'
go test -count=1 -parallel=1 -fuzz '^FuzzConservation$' -fuzztime=2s ./fixtures/native-accounting
$env:GOOS = 'linux'
$env:GOARCH = 'amd64'
go build -buildvcs=false -trimpath -ldflags '-s -w -buildid=' -o runs/native-ledger-go ./fixtures/native-accounting/main.go
Get-FileHash -LiteralPath 'runs/native-ledger-go'
```

Engine output, archived inputs and report exports stay local. The operational baseline and remaining property coverage are recorded in [results](PHASE11_RESULTS.md) and [backlog](PHASE11_BACKLOG.md).
