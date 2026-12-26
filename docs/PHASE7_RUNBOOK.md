# Local assessments, lending and knowledge retrieval

The assessment CLI binds a named local assessment to a pinned, project-owned benchmark scope. Supported language and build are declared in the manifest. Existing standalone commands remain available. Arbitrary paths, deployment addresses and unsupported benchmark families are outside this runner's admission scope.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py capabilities
& $python -I -S -B src/assessment.py providers
& $python -I -S -B src/assessment.py init my-lending-pilot --benchmark lending
$job = & $python -I -S -B src/assessment.py start my-lending-pilot --queue-only | ConvertFrom-Json
& $python -I -S -B src/assessment.py status $job.id
& $python -I -S -B src/assessment.py resume $job.id
& $python -I -S -B src/assessment.py report $job.id
& $python -I -S -B src/assessment.py knowledge 'compound lending interest accrual reserve'
```

Omit `--queue-only` for immediate execution. `cancel <id>` stops an active task. A separate terminal can poll `status <id>`. The report binds scope and run digests, normalized outcomes, raw bounded tool artifacts, versions, timings, and cumulative child peak RSS. The same SQLite lease and WSL containment rules apply. Availability checks verify runtime file presence. Only actual tool results establish completion. Mock, skipped and unavailable AI paths do not change deterministic evidence.

## Lending controls

The fixture uses an integer debt ledger with no asset transfers. It computes floor-rounded interest and reserve share, then attributes the remainder to suppliers. Foundry exercises 64 seeded rate/cut cases with four accrual steps each, one zero-rate check and two matched incorrect controls. SymPy recomputes observed transition deltas with exact rational arithmetic. It uses separately stated initiation, preservation and nonvacuity checks modeled on Counterflow's verification structure. This is a proof of an abstract accounting identity plus an independent numerical check of six measured transitions. It does not prove Solidity overflow behavior or cover a full lending protocol.

The intact case and two intended discrepancies establish calibration. They do not measure market-wide accuracy or production lending safety. No collateral, liquidations, oracle dependencies, tokens, bridge messages, or paused market behavior are implemented in this fixture.

## Tool provenance

|Component|Role and limits|Provenance|
|---|---|---|
|Foundry 1.7.1 with solc 0.8.30|Pinned build and dynamic checks under existing WSL runtime. Times include tool invocation. Fuzzing uses a fixed seed.|[Vault environment](VAULT_PIPELINE.md)|
|SymPy 1.14.0|BSD-3-Clause, exact symbolic and rational arithmetic, invoked from a verified pure wheel.|[PyPI](https://pypi.org/project/sympy/1.14.0/). Wheel SHA-256 `e091cc3e99d2141a0ba2847328f5479b05d94a6635cb96148ccb3f34671bd8f5`.|
|mpmath 1.3.0|BSD-style dependency. Kept in the jail as an unchanged pure wheel.|[PyPI](https://pypi.org/project/mpmath/1.3.0/). Wheel SHA-256 `a0b2b9fe80bbcd81a6647ff13108738cfb482d481d826cc0e02f5b35e5c88d2c`.|
|Pashov entry-point helper|MIT source. Only its text parser receives the single pinned ledger file. Emits source locations, not security findings. Does not resolve Solidity inheritance or modifiers semantically.|[Pinned original](https://github.com/pashov/skills/blob/eacfc09b365d2697b83355909d0300607e596ffc/x-ray/scripts/entry_points.py). [Notices](THIRD_PARTY_NOTICES.md)|
|Echidna 2.4.0|Version qualification only. Default threads hit the existing cgroup limit. `+RTS -N1 -RTS` succeeded without changing that limit. Campaign intentionally marked skipped until its compiler and property adapter are exercised.|[Release](https://github.com/crytic/echidna/releases/tag/v2.4.0). Archive SHA-256 `a77a90501dd6269e12807156e9d409b160ce0c87fbb36fe323a896a4fb7a2d1d`. Binary SHA-256 `a3f1ff5116839965524af797702c1fa4e57793ece8d9cd5365c0381fea1a6da4`.|

## Historical knowledge pilot

The local index stores source titles, URLs, publisher, family IDs, review date and original short summaries. It ranks topical overlap and abstains when fewer than two curated topic tokens match. The calibration questions are known, so report top-first retrieval on those questions only. Historical public audit context is not a recorded defect in the synthetic contract.

Compound III audit coverage is linked rather than imported. Solodit remains a future account-backed candidate. Review the [documentation](https://docs.solodit.cyfrin.io/), [terms](https://solodit.cyfrin.io/terms-of-service) and dataset-specific rights before approved access. The public [solodit_content repo](https://github.com/solodit/solodit_content) does not establish a single license covering all reports. The project makes no Solodit calls, stores no report corpus, and assumes no quota. Grow the link registry only after sourcing and annotating each entry.
