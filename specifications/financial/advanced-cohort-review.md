# Independent cohort reference review

Status: proposed, not executed. Arithmetic below is derived; supplied text observations are labeled separately.

## Authority and correction

Observed — `specifications/financial/advanced-cohort-margin.md:5`: "Long and short funding signs are opposite." Line 7: "Equity is netted after instrument valuation, while maintenance remains gross." Line 9: "remaining unrealized PnL is not treated as available liquidation cash."

Observed — line 13 states: `account_cash + insurance + keeper_cash + funding_counterparty_cash + realized_counterparty_cash - residual_debt = initial_total`.

Derived specification error — a successful withdrawal decreases account cash without changing any listed compensating ledger. The stated identity therefore fails after an allowed withdrawal. This proposal openly adds local `withdrawn_cash`, not an external transfer, to its left-hand side. All other financial equations remain unchanged. Lead approval of this amendment is required.

## Deterministic JSON contract

`build_reference()` returns schema 1 and three scenarios. Initial fields are `cash` (two prefunded, nonnegative balances), `insurance`, and `positions` (two configured quantity pairs). Accounts initially have no open positions. Quantities, rates, and signed snapshot values use canonical `{positive:n,negative:n}` magnitudes; at most one magnitude is nonzero.

Every action record contains `input`, `accepted` (0/1), `reason`, complete `before` and `after` snapshots, and `state_unchanged` (0/1). Snapshots contain configuration, both accounts, every shared ledger, per-instrument valuation, aggregate equity/gross/maintenance/health, and reconciliation. Invalid-mark snapshots retain complete state but have `valuation:null`: no substitute marks are invented.

Inputs have exactly these fields:

- `initialize`: `kind,account,marks`.
- `fund`: `kind,rates,marks`; settles both accounts atomically.
- `withdraw`: `kind,account,amount,marks`.
- `liquidate`: `kind,account,instrument,marks`.

Indices are 0/1; marks are two positive integers. Funding rates are two signed-magnitude objects. Amount is a positive integer. Input magnitudes are bounded by 10^9; stored scalar magnitudes by 10^30. Python exact integers avoid intermediate truncation; these bounds keep the implemented arithmetic within signed 128-bit range. Replay batches have at most 64 actions. Validation failures roll back all financial/configuration state.

Assumed conventions, not additional policy claims: zero cash is unfunded; opening has no unstated initial-margin gate; closed entry prices are retained; subsequent shortfalls accumulate debt. Existing debt blocks initialization but does not change the policy's explicit equity equation. Repeated-close validation precedes health; residual-debt validation precedes already-initialized validation.

## Independent expectations and grading

Frozen fixture rows contain manually derived cash, funding, debt, counterparty, PnL, notional, maintenance and health values. Fixture construction never invokes `Reference`; only sign encoding, integer summation, and structural copying are shared concepts. Expectations have counts 42, 37 and 34, respectively. Structured snapshots are separate from this scalar-projection budget.

Use `Reference(scenario['initial']).replay(scenario['actions'])` for independent replay. The method consumes only each record's `input`; it ignores expected snapshots. `read_symbol(report, symbol)` retrieves a nonnegative scalar observation. Compare complete action snapshots separately, including inactive accounts and rejected transitions. For a later implementation recorder, use its raw observations, never this reference's expected values as observations.

Observed — `src/verification.py:38` requires `return type(value) is int and 0 <= value < bound`. Lines 193–195 validate nonnegative recorder rows and select `row[1]`. Thus positive/negative magnitudes need distinct measurement bindings; this proposal does not invent manifest properties or runtime bindings.

## Derived controls

Funding-withdrawal: funding is +10/-9, counterparty +1; shocked equity 130/29 and maintenance 36/32. Withdrawal 55 fails despite sufficient cash; 54 leaves equity exactly 36. Opposing equal quantities still require gross maintenance.

Partial-insurance: first close realizes -150, costs 2, consumes insurance 7 and creates debt 125. The remaining loss is not liquid cash. The second close adds debt 32, reaching 157; keeper/counterparty balances reach 4/180.

Positive-realization: closing the profitable leg realizes +30 and costs 2, leaving cash 43 but equity -17. Insurance stays 10. Closing the remaining leg costs 3, consumes insurance and leaves debt 10; keeper/counterparty balances become 5/30.

These distinguish all six requested control errors. No implementation defect or recorder discrepancy is established. No price authenticity, liquidity, general adequacy, or flash-liquidity resistance follows from these fixtures.
