# Phase 8 local assessment runbook

Run these commands from the existing project root in PowerShell.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py capabilities
& $python -I -S -B src/assessment.py provider-config
& $python -I -S -B src/assessment.py providers
& $python -I -S -B src/assessment.py ingest my-amm-intake --source fixtures/amm --authorize-local-metadata
& $python -I -S -B src/assessment.py projects
& $python -I -S -B src/assessment.py inspect my-amm-intake
& $python -I -S -B src/assessment.py init my-amm --benchmark amm
$job = & $python -I -S -B src/assessment.py start my-amm --queue-only | ConvertFrom-Json
& $python -I -S -B src/assessment.py resume $job.id
& $python -I -S -B src/assessment.py status $job.id
& $python -I -S -B src/assessment.py report $job.id
& $python -I -S -B src/assessment.py mock-review $job.id
& $python -I -S -B src/assessment.py export $job.id
& $python -I -S -B src/assessment.py knowledge 'uniswap amm constant product reserve'
& $python -I -S -B src/phase2.py analyze --control engine-check --run
```

`cancel <job>` stops an active assessment. Run `status <job>` in a second terminal to poll it. JSON exports are written once to `runs/exports/<job>.json` after verification. The JSON report includes each completed, failed, skipped, or unavailable tool, normalized evidence and bounded raw observations. The command `provider-config` validates the existing configurable profile file and emits only profile IDs, roles, enablement and credential counts. It opens no credential store. The existing provider modules remain responsible for live credentials and approval. The optional local `mock-review` reads only verified AMM or ERC-4626 evidence and uses no provider.

## Metadata intake and execution scope

Place an explicitly authorized local package below `assessments/`, or use an existing package below `fixtures/`. Supply its relative location with forward slashes. The intake collects file roles, language observations, compiler declarations, dependency names or library paths, tests and documentation locations and SHA-256 values. It skips hidden entries and dependency/build directories and refuses linked entries. It imposes a 256 KiB per-file and 16 MiB total read budget. A Foundry TOML compiler version is reported if explicitly set. Hardhat JavaScript and TypeScript configuration is detected by filename without running it. Unknown or computed versions remain uninspected, and dependency URLs or paths appear as `non_registry_spec`. It does not resolve dependencies, download packages or compile. Inventory records remain distinct from runner-authorized benchmark scopes.

The existing WSL compilation and evidence stages take only pinned synthetic inputs. Completed evidence remains readable across changes. Older queued jobs whose hashed adapter inputs changed will be blocked on resume. Recreate those jobs under the updated adapter when needed.

## AMM evidence

Foundry checks state transitions, product monotonicity and accounting consistency. It uses 64 seeded cases with two operations per case and separate labeled reserve and fee controls. Python Fraction independently solves the curve and recomputes expected balances and fees from six observed rows. Echidna uses a separate execution engine and tests reserve and fee properties on the same ledger. The one-thread seed-129 campaign caps transactions at 160 per control with sequences of length eight and at most 32 shrinking attempts. It uses the official Echidna 2.4.0 binary, Crytic Compile 0.3.11 from the existing pinned Slither package bundle, and Solidity 0.8.30. The wrapper only invokes these inside the existing jail. Crytic Compile's allowed Solidity imports are restricted to the staged AMM directory. No Slither invocation is required for this campaign.

Echidna 2.4.0 emits progress text before JSON. It also labels JSON property rows `name` and may mark the trailer successful while shrinking a confirmed failure. The adapter requires the final bounded transaction count, named falsification messages, matching failure states in JSON and the expected process exit. Do not treat the JSON `success` field as a property result. Raw logs remain available for evidence review.

## Standalone engine provenance

| Runtime | Verification and scope |
|---|---|
| [Halmos 0.3.3](https://pypi.org/project/halmos/0.3.3/) | The wheel-only Python 3.12 Linux dependency resolution is in `tools/locks/phase8-symbolic.lock`. The WSL package digest is `f505a02fca18df0629a1354152bbbdab960b63737ba6a0cf6e1e5d3343906e6e`. Halmos builds the arithmetic fixture with the pinned Foundry and solc and uses the existing Z3 executable. Its two symbolic inputs are uint8. |
| [Gambit 1.0.6](https://github.com/Certora/gambit/releases/tag/v1.0.6) | Official Linux release asset. GitHub did not publish an asset digest in the release metadata. The retained byte digest is `76321d84564ff4d8222bfb359f1fe67eae69f21e689dbc9c23760257a94864fa`. Only binary-operator mutations of the standalone pure arithmetic fixture are evaluated. |
| [Counterflow solver](https://github.com/KryptosAI/counterflow/tree/14f0ba44c4d351ca3971d573e82c8d13ea981a47/solver) | Two pinned source files and the MIT license. Archive digest `bb647ab1c2e522d41b161d99b1d8fb1396dd2e28928aee97014fcd1e82fe4fc9`. Uses the locked Z3 Python 4.12.6.0 package. No Node CLI, language model, remote service or upstream benchmark corpus runs. |

These are fixed local pilots. The counterflow model is abstract, Gambit measures the strength of the supplied test, and Halmos checks only the bounded arithmetic harness. Each uses the existing cgroup, namespace, process limits and artifact envelope. See [measured outcomes](PHASE8_RESULTS.md).
