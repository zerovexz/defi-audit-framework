# Reviewed educational transfer specifications

These inputs are project-owned local educational code and data. Policies are fixed independently of execution. One development agent wrote the specifications and implementation. Arithmetic and scope were reviewed separately against the declared policy and before the first compile. No fresh external reviewer participated.

## Returned cash and custody

The facility holds 100 units and the separate borrower holds 20 units. The vault and borrower debit their own balances in a separate custody contract. On a committed advance, the custody ledger's actual repayment must exceed the actual advance by at least one unit. Track initial and final balances of both actors, cumulative custody debits and repayment credits, and the facility's per-operation receipt. Declared amounts alone do not satisfy the accounting requirement. An underpaid ordinary request must leave the entire observed projection unchanged.

| Operation | Accepted | Pool | Borrower | Cumulative sent | Cumulative returned | Latest advance | Latest returned |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Opening | uncalled | 100 | 20 | 0 | 0 | 0 | 0 |
| Advance 30 and return 31 | yes | 101 | 19 | 30 | 31 | 30 | 31 |
| Request 30 and return 30 | no | 101 | 19 | 30 | 31 | 30 | 31 |
| Advance 17 and return 19 | yes | 103 | 17 | 47 | 50 | 17 | 19 |

## Perpetual reference mark and keeper attribution

The fixed-position market opens with 100 reserve, 20 long margin, zero trader payout and zero keeper credits. A locally registered feed holds a quote of nine at round one from its own contract. A second local feed has a different identity. Only the registered contract's data can enter market state. An ordinary funding debit of three moves margin to reserve. With position size two and opening price 12, the losing position absorbs six units at mark nine and has 11 margin remaining. Two cash units go to designated keeper slot 7, with slot 8 remaining at zero. Trader payout is 11. The reserve closes at 107. A settlement with no matching recorded round leaves positions and credits unchanged. Price provenance here means the local source and bound round, with external price truth out of scope.

| Operation | Accepted | Mark | Round | Reserve | Margin | Keeper 7 | Keeper 8 | Trader |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Record feed 1 | yes | 9 | 1 | 100 | 20 | 0 | 0 | 0 |
| Read feed 2 | no | 9 | 1 | 100 | 20 | 0 | 0 | 0 |
| Debit funding 3 | yes | 9 | 1 | 103 | 17 | 0 | 0 | 0 |
| Settle keeper 7, round 2 | no | 9 | 1 | 103 | 17 | 0 | 0 | 0 |
| Settle keeper 7, round 1 | yes | 9 | 1 | 107 | 0 | 2 | 0 | 11 |

## Native receipt journal

The Go package accepts reserve, pending liability, requested delivery and actual receipt as four non-negative integer inputs. A payment closes the requested portion only when the reserve and outstanding liability suffice and the receipt exactly equals the request. Reject insufficient reserves and mismatched receipts without committing balances. A malformed frame exits with status 2. The reference wire ledger is independent of Go output. This admits exact reviewed standard-library source bytes and a reviewed bounded test interface, without extending admission to dependencies or production provisioning.
