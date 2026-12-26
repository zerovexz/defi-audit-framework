# Weighted transition package

This project-owned, two-coin ledger models one swap direction at fixed 2:1 weights. The exact invariant is proportional to the cube root of x²y. The output must be the greatest integer that still preserves x²y. The separately specified input fee rounds down in input units. The first LP receives three fifths rounded down and the second LP receives the rest. The pricing reserve receives net input while accounted custody includes the LP fee debt.

The recorder observes consecutive swaps, per-LP and reserve reconciliation, rejected minimum-output state preservation and an exact zero-fee boundary. The liquid assets are simulated integer balances with no ERC-20 transfers or fee claims. The pinned source bundle uses the local Forge recorder without evaluating package scripts. [Invariant provenance](https://github.com/balancer/docs-developers/blob/main/resources/pool-math/weighted-math.md)
