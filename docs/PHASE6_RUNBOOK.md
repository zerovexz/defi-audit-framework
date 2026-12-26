# ERC-4626 fixture and evidence review

## Run the benchmark and inspect evidence

```powershell
$python = '.\.venv\Scripts\python.exe'
$run = & $python -I -S -B src/phase2.py analyze --control erc4626 --run | ConvertFrom-Json
& $python -I -S -B src/phase2.py status $run.id
$mock = & $python -I -S -B src/review_board.py mock --run $run.id --workers 2 | ConvertFrom-Json
& $python -I -S -B src/evidence_report.py --run $run.id --review $mock.report.review_id
& $python -I -S -B src/evidence_report.py --provider-status
```

The existing queue and WSL jail run the benchmark with the same network denial, provenance checks, cancellation, timeout and process limits. Use `tasks` while a job is active. The worker stores raw bounded tool output and normalized evidence under the run hash. The evidence report keeps one row per claim and source run, with each linked engine or model verdict as a separate observation. Unverified AI claims and mechanically grounded AI observations remain advisory. Mock reports are kept for debugging but excluded from actual evidence.

The fixture uses OpenZeppelin's no-fee ERC-4626 implementation over a synthetic standard ERC-20. The lifecycle test executes deposit, mint, withdraw and redeem, and reconciles underlying asset balance and share supply. A delegated withdrawal control covers missing allowance and exact consumption. Two separate read-only controls model a caller-dependent quote and an excessive advertised redemption limit. Hypothesis compares the mathematical floor operation against integer inequalities and searches for a discrepancy in a separate abstract rounding control. It does not execute or prove the contract.

## Reproducible inputs

|Pinned item|Purpose|Provenance|
|---|---|---|
|OpenZeppelin Contracts 5.4.0|Working stock ERC-4626 and ERC-20 implementation for the synthetic fixture|[Release](https://github.com/OpenZeppelin/openzeppelin-contracts/releases/tag/v5.4.0). npm archive SHA-256 `4e4d51f18935b32f0c877bf666ac37f5e5a98e75f03e7a77eb7569f84701f680`. MIT. The archive is verified at launch and extracted without package scripts.|
|a16z ERC4626 conversion property|Caller-invariance specification and comparative check adapted to the local Forge harness|[Pinned source](https://github.com/a16z/erc4626-tests/blob/ac485460e014f22807c1ff687e0b4dc3af96ee40/ERC4626.prop.sol). AGPL-3.0 test-only adapter, source and license retained.|
|Hypothesis 6.151.9|Generated rational/integer boundary checks and shrinking|[PyPI](https://pypi.org/project/hypothesis/6.151.9/), pure wheel SHA-256 `7b7220585c67759b1b1ef839b1e6e9e3d82ed468cfc1ece43c67184848d7edd9`, MPL-2.0.|
|Sorted Containers 2.4.0|Hypothesis dependency|[PyPI](https://pypi.org/project/sortedcontainers/2.4.0/), pure wheel SHA-256 `a163dcaede0f1c021485e957a39245190e74249897e2ae4b2aa38595db237ee0`, Apache-2.0.|

Use the real tool artifact ID when requesting a review. Forge uses one thread, a fixed seed and 64 fuzz cases. Hypothesis uses 160 generated examples, deterministic settings and no example database. Tool limits are eight seconds for Forge and six seconds for Hypothesis under the existing worker wall deadline. Retain the package and license notices before redistributing fixture code or tool artifacts.
