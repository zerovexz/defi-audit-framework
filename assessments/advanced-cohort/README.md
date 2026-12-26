# Educational Cohort

Proposed Solidity implementation; not compiled or executed. No authorization, tokens, oracle, external calls, recorder, expected values, or scenario constants. Configured quantities use `[account][instrument]` indexing.

## Policy evidence

Observed source: `specifications/financial/advanced-cohort-margin.md`.
- Line 7: "Equity is netted after instrument valuation, while maintenance remains gross."
- Line 9: "remaining unrealized PnL is not treated as available liquidation cash."
- Line 13: "account_cash + insurance + keeper_cash + funding_counterparty_cash + realized_counterparty_cash + withdrawn_cash - residual_debt = initial_total".
- Line 15: "configured quantities are inactive until a funded `initialize(account,marks)` operation opens them at the supplied marks."
- Line 15: "Closed entry prices are retained; further shortfalls accumulate residual debt."

## Implementation contract

Derived design: Solidity ^0.8.24, checked int256 arithmetic. Every numeric input has magnitude at most 10^9; marks must be positive. Every stored numeric scalar has magnitude at most 10^30 after successful transitions. Derived metrics may exceed the stored-state cap. No initial-margin admission check is added. Funding validates marks but neither revalues cash nor gates on health. Uninitialized quantities remain zero.

Reverts roll back complete state, including bounds or audit failures. Fixed-size ABI arrays define dimensions; insufficient/malformed ABI payloads reject. Trailing ABI bytes are not interpreted as extra instruments. `audit()` returns the signed conservation left-hand side; every successful mutation checks equality with initial total. Debt is not deducted from the specified equity calculation and is never forgiven.

## Stable vectors

All indices are zero-based; booleans are 0/1.

`state()` has 30 entries:
- 0–2: initial deposits 0,1; initial insurance.
- 3–6: configured quantities 00,01,10,11.
- 7–11: insurance, keeper cash, funding counterparty cash, realized counterparty cash, initial total.
- Account `a` starts at `12+9*a`: initialized, cash, quantity0, quantity1, entry0, entry1, cumulative funding paid, residual debt, cumulative withdrawn recipient cash.

`snapshot(marks)` has 51 entries:
- 0–29: identical to `state()`.
- 30–31: supplied marks.
- Account `a` starts at `32+9*a`: leg PnL0, leg PnL1, total PnL, equity, leg notional0, leg notional1, gross notional, maintenance, health.
- 50: signed conservation left-hand side.

Use `state()` before/after bad-mark calls. Lead must compile, execute independent-reference comparisons, verify rejected-state equality, and exercise all six required controls from policy line 17. No execution or production assurance is claimed.
