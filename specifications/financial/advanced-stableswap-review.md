# Exact reference review

## Mathematical consistency

**Observed source:** `specifications/financial/advanced-stableswap-shocks.md:7` defines `P(d,x,y) = d^3 + 4*x*y*(Ann-1)*d - 4*x*y*Ann*(x+y)`. Line 9 requires `P(D)<=0<P(D+1)`.

**Derived:** for positive reserves, the derivative with respect to d is `3*d^2+4*x*y*(Ann-1)>0`. Also `P(0)<0` and `P(x+y)=(x+y)*(x-y)^2>=0`. Thus the real nonnegative root is unique and integer bisection yields its unique floor. No mathematical correction is warranted.

**Observed source:** line 11 explicitly warns, `It need not decrease near zero.` **Derived:** fixing positive d,u gives the quadratic `-4*Ann*u*z^2+4*u*((Ann-1)*d-Ann*u)*z+d^3`. Its discriminant is positive and root product negative; exactly one root is positive. Consequently the predicate `P<=0`, not polynomial monotonicity, supports positive-integer bisection. This distinction prevents an incorrect implementation without changing policy.

## Certificates and lifecycle

Every initialized before/after snapshot carries its D bracket. Each accepted swap additionally carries the fixed opening D and exact `P(d,u,z-1)>0>=P(d,u,z)` certificate, including coefficients. This proves the conservative ceiling reserve; actual post-swap D is independently bracketed and checked against opening D. Rejected hypothetical calculations are separately scoped.

The 19-action portfolio includes two imbalanced joins, both swap directions, a partial exit, complete personal exit by B, historical claims by both LPs, and B's claim after losing all shares. Input 101 has ceiling fee 2 rather than floor fee 1. Rejections cover zero net input, impossible slippage, overburn, unauthorized entry, overclaim and full closure. All records retain 23-field snapshots; 57 scalar expectations are sampled.

The small preliminary burn and second deposit are selected solely by integer reference arithmetic. Selection guarantees a nonintegral share quotient. Exact action inputs, decisions, balances and certificates become frozen when the lead serializes `build_reference()` before any candidate run. Replay can verify the frozen records; no recorder derives expectations from runtime observations.

## Opposed controls

**Derived applicability, frozen before execution:** Ann=100 is exercised by the first imbalanced join; upward mint rounding by the second join; downward output-reserve rounding by the first swap's strict ceiling; gross-input reserve accounting by fee-bearing swaps. Historical-credit redistribution is exercised at the second join and B's complete personal exit. Assertions guard the rounding and historical-entitlement witnesses. These are applicability labels, not observed detections.

**Assumed setup:** each fixed role has sufficient initial allowance, represented by a debited shadow ledger. Address construction, ERC20 behavior and runtime authorization implementation remain integration obligations.

**Missing measurement:** no Solidity source, candidate observation or control execution was supplied. This review reports no source defect, recorder discrepancy or measured detection. Consistent with line 31, `No general StableSwap domain, convergence, economic robustness or source-equivalence claim follows from these finite traces.` Local lead execution and adjudication remain necessary.
