# Fixed concentrated-range educational pool

Status: proposed Solidity 0.8.30 implementation; not compiled or executed.

## Setup and unresolved supply conflict

Use two distinct copies of the supplied Asset and distinct nonzero A, B and trader addresses. The fixture, not bootstrap, funds actor wallets. A approves 200 X and 600 Y; B approves 400 X; the trader approves swap inputs. Anyone may trigger bootstrap once. Do not transfer tokens directly to the pool: unsolicited custody makes audits fail, and no recovery function is provided.

Observed source conflict: supplied `assessments/milestone-weighted-trace/contracts/Asset.sol:22-23` says `totalSupply = 90000;` and `balanceOf[msg.sender] = totalSupply;`. Specification `specifications/financial/advanced-concentrated-crossing.md:9` says `Every asset total remains 30000.` The copied token cannot meet that total. Lead adjudication is required; this implementation does not conceal or repair the mismatch. Funding A, B and T with 10000 each does not remove remaining supply.

## Arithmetic and ownership

Derived implementation of specification line 5, `Charge ceil(ideal input) and pay floor(ideal output) PER SEGMENT.` Prices use scale 1000000. Strict crossings split at 2000000; exact-boundary endpoints do not create zero-length segments. Starting at that boundary selects B upward and A downward. Stored liquidity at the destination uses the last movement direction; the next move independently reselects it.

Specification line 7 requires `the final segment receives the remainder.` Fees use charged-input weights, separate custody buckets and owner-specific credits. Claims accept asset 0=X or 1=Y and positive amounts no greater than the caller's credit.

## Stable snapshot layout

Each entry is uint256:

| Index | Meaning |
|---|---|
| 0 | Initialized: 0 or 1 |
| 1 | Integer sqrt price |
| 2 | Active liquidity |
| 3 | Last direction: 0 initial, 1 up, 2 down |
| 4,5 | Trading reserves X,Y |
| 6,7 | Fee inventories X,Y |
| 8,9 | A credits X,Y |
| 10,11 | B credits X,Y |
| 12,13 | A wallet X,Y |
| 14,15 | B wallet X,Y |
| 16,17 | Trader wallet X,Y |
| 18,19 | Pool custody X,Y |
| 20,21 | Token total supplies X,Y |

All named participant balances are included; arbitrary token holders are not enumerable. Before bootstrap, pool accounting fields are zero. `audit()` checks each custody balance equals reserves plus fees and each credit sum equals its fee inventory. Mutating entry points audit before and after; failures revert all nested ordinary-token transfers and accounting changes.

## Review handoff

Lead must resolve supply policy, compile, and independently run the prescribed sequence, rejection/state-rollback checks and five opposed source controls from specification lines 11-13. No reference, recorder, execution results or financial-security assurance is supplied.
