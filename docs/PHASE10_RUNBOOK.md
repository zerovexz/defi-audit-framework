# Phase 10 independent package evaluation

Run from the existing project root in PowerShell. All five Phase 10 packages are enrolled. These commands start or replay the staking benchmark.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py capabilities
& $python -I -S -B src/assessment.py inspect p10-rewards
& $python -I -S -B src/assessment.py dashboard p10-rewards --debug
$job = & $python -I -S -B src/assessment.py start p10-rewards --queue-only | ConvertFrom-Json
& $python -I -S -B src/assessment.py resume $job.id
& $python -I -S -B src/assessment.py status $job.id
& $python -I -S -B src/assessment.py report $job.id
& $python -I -S -B src/assessment.py evaluate $job.id --key p10-rewards --key-sha256 db1794eb924dec9c3515fb37ce024f93171d9db0319022301f954dd25b5654c0
& $python -I -S -B src/assessment.py export $job.id
```

Omit `--queue-only` for immediate execution. Use `cancel <job>` to request cancellation. Use `dashboard <project>` for the latest saved snapshot. Debug mode adds timings, version, diagnostic codes and artifact pointers. Both dashboard modes omit raw process streams and credential data. The `report` command supplies the full verified artifact. The `evaluate` command is for the evaluator after evidence collection. It emits JSON and checks both the key commitment and its bound manifest digest.

|Enrolled project|Manifest SHA-256|Scoring key SHA-256|
|---|---|---|
| `p10-rewards` | `80aae8602c0cb9e41d90b368dda8a6496662a839344ec9949683f74f5d6803c0` | `db1794eb924dec9c3515fb37ce024f93171d9db0319022301f954dd25b5654c0` |
| `p10-lending` | `11c3480bb46dc90ff971219b6824aa429abafa515340688e534e210c91939b5e` | `1b4444dbd952c09a7f08f79400fb2dbb0f58d4773e73696712c2f4e34a389fa8` |
| `p10-vault` | `caa0fe897898e3e95a1d7c4391cff8a5bf1b31a108de4f0a9e3f3e157a748ec7` | `9b6fdb094da3530b3d30cc0d0c0c513e8cb15b6d902e8af21c62b43bcc260cca` |
| `p10-amm` | `6b4be118cdd5e2c7c7eb7cce06c415850284cb8ad321cf6bc00e8245072423a4` | `ec576ff4600c4e65f4d0162ef4edc0fa455ea93b9b91e859203e4be5d063dfd2` |
| `p10-governance` | `ab676a748e8568e20968355842b033bed2c0b48f8bf8bfae376ea274dec042b9` | `d5906bed87a7fd891e44b2ebca864b8632254af5cae2b0453e158d88293ea767` |

For a new enrollment, substitute an unused local name and the reviewed manifest digest.

```powershell
& $python -I -S -B src/assessment.py enroll rewards-repeat --source assessments/p10-rewards --manifest-sha256 80aae8602c0cb9e41d90b368dda8a6496662a839344ec9949683f74f5d6803c0 --authorize-local-analysis
```

## Reusable package format

A version 2 `assessment.json` includes the compiler and build declaration, source root, hash maps for Solidity, one reviewed observation harness and documentation, protocol category, specification path and optional static-analysis entry source. All five packages use the same `recorded_relations` review profile. Adding a package with these existing operations requires package files, a new manifest and optional evaluator labels. The evaluator's exact-integer operations cover equality, addition/subtraction, floor, ceiling, half-up multiplication/division and square root. There is no expression interpreter or arbitrary rule-code execution.

The worker receives only approved sources and its reduced execution manifest. A fixed five-word event shape and topic identify the observations. Unrelated application logs stay in the evidence but outside scoring. The host checks the verified rows against an admitted specification after the run. The separate `evaluation/` files hold committed expected labels, are excluded from staging and are never sent to an AI tool. The current controls were designed by the project and do not constitute an independent blind defect corpus.

The optional static adapter uses the pinned Slither package against the reviewed entry source. It runs the same three detectors on rewards and AMM to fit the existing 256 KiB output bound. It records source references and maintains static warnings as unadjudicated. Other engines retain their working existing fixture commands. Resource fields identify wall time, direct child CPU, and cumulative child peak RSS where present.

The five packages and supported scope are detailed in the [benchmark plan](BENCHMARK_PLAN.md). [Measured outcomes](PHASE10_RESULTS.md)
