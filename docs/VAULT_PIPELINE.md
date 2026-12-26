# Local synthetic vault pipeline

The CLI uses the existing SQLite queue and its lease fencing and evidence transactions. Admission requires the fixed project-owned manifest and four pinned input files. Python on Windows coordinates the run. Ubuntu WSL2 runs a fresh jail for every attempt. The only approved project in this milestone is `synthetic-vault`.

## CLI

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/phase2.py capabilities
& $python -I -S -B src/providers.py status
$run = & $python -I -S -B src/phase2.py analyze --project synthetic-vault --run | ConvertFrom-Json
& $python -I -S -B src/phase2.py report $run.id
& $python -I -S -B src/phase2.py status $run.id
```

Omit `--run` to queue a task for `resume <id>`. Use `tasks` from another terminal for live state and IDs, then `cancel <id>` to stop an active run. Controls `probe`, `invalid` and `delay` demonstrate isolation, malformed compilation and timeout. An expected invalid control produces a failed task. To rerun a completed benchmark, submit a new run. Dashboards can read the same JSON without new control paths.

The report shows tool and property outcomes separately. JSON status includes the per-tool exit code, error class, normalized tests or warnings, and bounded raw output. Raw and normalized evidence are persisted together and checked against a SHA-256 on read. Reports stay local. The database is trusted workspace state and the digest is a corruption check.

## Runtime and limits

The launcher creates mount, PID, IPC, network and UTS namespaces. A temporary chroot uses a 256 MiB tmpfs. The worker runs as UID/GID 65534 with no new privileges. It receives the fixed Solidity inputs, verified binaries, packages and selected read-only system library trees. It checks hidden host paths, immutable input, fresh scratch, empty inherited environment, network denial, process limits and PID isolation before starting the tools.

The outer Linux scope applies cgroup v2 limits of one CPU equivalent, 1 GiB memory, zero swap and 32 processes/threads. Per-process limits include 10 CPU seconds, 4 GiB address space, 64 descriptors and 256 KiB output per file. Forge has an eight-second step deadline and Slither seven seconds. The Linux watchdog has an 18-second wall deadline with a 21-second fallback. The host gives WSL a 26-second wall budget and up to four additional seconds for pipe shutdown before killing its client. The 38-second lease fences late completion. The host sends a heartbeat twice per second. A closed pipe or four seconds without a heartbeat triggers group termination, including when WSL retains the pipe after a controller crash. This configuration is verified against the trusted fixture and local probe. A broader project admission policy still needs review and containment tests specific to external builds.

## Dependencies and provenance

|Component|Revision and origin|Checks and restrictions|
|---|---|---|
|Forge|[Foundry v1.7.1](https://github.com/foundry-rs/foundry/releases/tag/v1.7.1), commit 4072e48705af9d93e3c0f6e29e93b5e9a40caed8|Official Linux amd64 archive SHA-256 cf7e688ed0c4c48adffca788b496076e31060b67ac5afe1e43dbb5499c20c88b. Extracted Forge SHA-256 4f77da0810de94325734855d0ad58d70640aa8a5b2a837608ddf8c26da34355c. Forge executes inside the jail with pinned solc, Cancun, one thread, offline, no FFI or test filesystem privileges.|
|Solc|[Official Linux index](https://binaries.soliditylang.org/linux-amd64/list.json), 0.8.30+commit.73712a01|SHA-256 f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7. Version checked inside each analysis run. Compiler is fixture-pinned.|
|Slither|[PyPI slither-analyzer 0.11.5](https://pypi.org/project/slither-analyzer/0.11.5/), crytic-compile 0.3.11|47 Linux wheels verified against PyPI SHA-256 and installed offline with pip 25.3 and the [lock](../tools/slither-wheel.lock). The launcher checks its local derived archive digest and unpacks into the jail read-only. Source and detector warnings are for review.|
|Exact reference|Ubuntu CPython 3.12.3, `fractions.Fraction`|Computes exact 4/3 for the selected deposit and floors it to 1. Compares this independently specified expectation with the observed EVM test results. It shares the fixture inputs and is not an independent EVM implementation.|

Runtime files stay under ignored `tools/vault-runtime/` on D:. No global PATH changes or admin installations were required. Ubuntu Python and libraries come from the already installed WSL distribution. Keep the upstream license notices in the wheel/archive distribution. Review GPL and AGPL obligations before redistributing any tool bundles.

## What the tests evaluate

|Property|Control|Expected result|
|---|---|---|
|VLT-001 deposit preview rounds down|Floor implementation|Input assets 2, starting assets 3, initial shares 2. Returns 1.|
|VLT-001 deposit preview rounds down|Ceiling control|Returns 2. The same floor assertion must fail and the returned-value assertion must pass.|
|VLT-002 deposit ledger reconciliation|Both implementations|Assets increase from 3 to 5 and share supply increases by exactly the quoted and minted shares. Both pass this distinct property.|
|Compiler failure|Deliberately malformed Solidity source|Build failure retained. Static and arithmetic checks skipped.|

These are finite examples on an integer ledger with no token behavior, live protocol state, price inputs, permissions review or full ERC-4626 semantics. The reference does not model overflow or other deposit amounts. Tool completion, property success and detector warnings have separate records. This fixture has one expected property failure and one expected pass for VLT-001. It cannot establish a general false-positive rate or justify promoting an entire taxonomy family.

## Reproduce acceptance

```powershell
& $python -I -S -B tests/test_foundation.py -v
& $python -I -S -B tests/test_phase2.py -v
& $python -I -S -B tests/test_vault.py --wsl -v
```

Run the WSL controls serially. They inspect short-lived project worker cgroups to verify cleanup, and test lease recovery after terminating the Windows controller.
