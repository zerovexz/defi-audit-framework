# Phase 9 unified local assessment

Run these commands from the existing project root in PowerShell.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py capabilities
& $python -I -S -B src/assessment.py provider-config
& $python -I -S -B src/assessment.py projects
& $python -I -S -B src/assessment.py inspect p9-rewards
& $python -I -S -B src/assessment.py dashboard p9-rewards
& $python -I -S -B src/assessment.py dashboard p9-rewards --debug
```

The `p9-rewards` and `p9-oz-math` assessments are already enrolled in this project. To run one, use the following commands. Use `p9-oz-math` in place of `p9-rewards` for the upstream library.

```powershell
$job = & $python -I -S -B src/assessment.py start p9-rewards --queue-only | ConvertFrom-Json
& $python -I -S -B src/assessment.py status $job.id
& $python -I -S -B src/assessment.py resume $job.id
& $python -I -S -B src/assessment.py report $job.id
& $python -I -S -B src/assessment.py export $job.id
```

Omit `--queue-only` for immediate execution. `cancel <job>` requests cancellation. In another terminal, run `dashboard <project>` again to refresh the snapshot. It displays the latest 20 jobs, engine states, error codes, recorded CPU and peak RSS, evidence pointers, provider status, and completed local review. Debug mode adds runner versions, timeouts, durations and diagnostic codes. Both modes omit raw process streams and credential fields. Report exports are exclusive writes under `runs/exports`. The current assessment path makes zero provider calls.

## Admit a package

Put a reviewed package below `assessments/` or `fixtures/`. The `ingest` command can passively inventory it before enrollment.

```powershell
& $python -I -S -B src/assessment.py ingest math-intake --source assessments/oz-math --authorize-local-metadata
& $python -I -S -B src/assessment.py enroll math-local --source assessments/oz-math --manifest-sha256 0f10dfbdaf178c0e7bff86e1c083cf89d67c0ff78966c9ce3a1776bb90d53c10 --authorize-local-analysis
& $python -I -S -B src/assessment.py enroll rewards-local --source fixtures/funded-rewards --manifest-sha256 d2ee855d3d0cb849d0b72108c75c6c314650961afc19c818ad891f0c55181269 --authorize-local-analysis
```

The names must be unused. Orient a reviewed `assessment.json` using the examples above. It names the source root, pinned Solidity 0.8.30, build system, source map, optional observation harness and review profile, and documentation checksums. Set `tests` to an empty object and `review` to null for compilation and architecture inventory alone. Review source and manifest bytes before providing the manifest digest. The user enrollment is an explicit authorization for that input set.

The gate checks the manifest, relative paths and file hashes on the host. The WSL staging helper verifies the same bytes again before copying only the approved Solidity paths into the jail. Solidity runs in standard JSON mode with the import callback disabled and a 256 KiB compiler-input budget. Foundry receives generated offline settings and runs only the approved observation entry point after compilation succeeds. Repository hooks, build scripts, dependency installers and production state are outside this workflow. The compiler source closure must be present in the approved mappings. Relative imports inside those mappings are supported. Package-manager resolution and arbitrary test suites remain unsupported.

## Evidence and reviews

The report includes the approved manifest and scope, compiler diagnostic codes, compiler-declared units, entry points and lexical source locations, each engine's normalized result and its raw artifact index. Exact post-run reference checks read the verified artifact after execution. They group matching claims while retaining supporting row IDs and preserve contradictory evidence. The report identifies seeded failures, abstract-model comparisons and mock or skipped AI work. An empty set of discrepancies only describes evaluated inputs.

The standalone tools from Phase 8 keep their original commands and can be inspected through the engine registry. A recorded artifact can be replayed as a new run under the current hash. Pending jobs with older adapter hashes fail closed. Create a new job under the current adapter if needed. [Phase 8 runbook](PHASE8_RUNBOOK.md)
