# StableSwap invariant quotes

This project-owned Solidity fixture calculates a two-asset invariant quote with a bounded integer iteration. Its separate reference brackets the positive root of a cubic using exact integer arithmetic. Both use normalized asset units and the declared amplification convention. The comparison allows a one-unit absolute difference from the exact mathematical value.

The fixture does not model actual swaps, fees, trading signals, depeg contagion, liquidity withdrawal, or deployments. A single altered recorded value calibrates the reference reviewer. [Curve mathematical specification](https://docs.curve.finance/developer/amm/stableswap-ng/utility-contracts/math/)
