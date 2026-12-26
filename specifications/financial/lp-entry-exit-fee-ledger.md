# Reviewed proposal: weighted LP entry, exit and historical fees

Status: derived specification, not execution evidence. The original acceptance gate remains unchanged and unsupported until independently measured.

## Domain and units

Assumed: two ordinary, exact-transfer assets X and Y; integer base units; no rebasing, callbacks, transfer fees or external prices. X has weight 2 and Y weight 1. Trading reserves R are separate accounting buckets from fee inventory V, even if custody shares an address. Cash custody must equal R + V per asset. All displayed amounts are base units; shares are integer liquidity units.

Use K = X^2 Y. Fees are floor(gross/100), retained in the input asset's fee bucket. Only net = gross - fee enters trading reserves. Zero-output trades are rejected. X-input output is Y - ceil(K/(X+net)^2). Y-input output is X - ceil(sqrt(K/(Y+net))). Both select the greatest integer output preserving K; one further output unit must violate K. Never use floating point.

Bootstrap is fixed: A deposits (10000,10000), receiving 100 shares. Subsequent joins request positive q shares and exact deposits (Xq/S,Yq/S). Reject if either fraction is nonintegral or supplied deposits differ. Exits burn q owned shares, with q < S, returning (floor(Xq/S),floor(Yq/S)); both outputs must be positive. Integer exit dust remains in trading reserves. Full exit by one LP is allowed when other shares remain; final pool closure is outside this fixture. Joining and exiting do not generate fees. This does not waive the required partial-exit acceptance test.

Integer transaction fields and stored monetary/share values are bounded by 2^64-1. The reference uses mathematical integers and exact Fraction values for intermediate calculations. An implementation must use checked arithmetic and exact rational representation; overflow or unsupported representation must reject atomically, never approximate. This sequence uses small values. General arithmetic safety outside the fixture remains unverified.

## Historical entitlement

Maintain per-asset global rational index I, per-LP checkpoint P, and rational settled credit C. Outstanding entitlement is E = C + shares*(I-P). When a fee f accrues, increase I by f/S, using the pre-existing share supply. Before changing an LP's shares, settle C := E and P := I. A new entrant therefore starts at the current index. On exit, settled historical credit survives the share reduction, including an LP's complete departure when others remain.

Claims specify integer asset amounts not exceeding floor(E). Settle first, subtract the payout from C and V, and transfer it to that LP. Preserve fractional credit; do not discard or redistribute dust. Reject a zero-total claim. At every committed transition, sum(E) = V exactly for each asset. The supplied workload makes all selected entitlement measurements integral. Arbitrary fractional-credit workloads require additional tests; no general rounding assurance is claimed.

In this sequence A earns the first 10 X alone. B's entry cannot acquire that historical fee. The reverse trade earns each LP 5 Y. A's partial exit cannot reduce its existing (10,5) entitlement. The subsequent 6 X fee splits 2 X to A and 4 X to B, giving final claims A=(12,5), B=(4,5).

## Deterministic fixture

Fund A, B and trader T with (30000,30000) each. All pool buckets start empty. Execute bootstrap, X swap of 1000, B's proportional join, Y swap of 1000, A's 50-share exit, and X swap of 600. Expected outputs are respectively 1720 Y, deposits (10990,8280), 628 X, withdrawal (5338,4387), and 924 Y. Supply evolves 100 -> 200 -> 150.

Before claims, reject: zero-share join; nonproportional join; A exiting 51 shares; swap with unattainable minimum output; A claiming (13,5); and T spending 31000 X despite insufficient balance. After the individual valid claims, reject another (1,0) claim from each LP. Each rejection must preserve the complete state, including wallets, reserves, fee buckets, supply, shares, indices, checkpoints and credits. Revert/status alone is insufficient.

After every accepted or rejected operation, independently reconcile each asset: wallets + trading reserve + fee inventory = 90000, and exact outstanding fee liabilities = fee inventory. Final reserves are (16608,12239), fee inventory is zero, and remaining shares are A=50, B=100.

## Measurements and recorder contract

The companion reference defines exactly 64 uniquely named scalar measurements, including intermediate reserves, entry/exit flows, historical entitlements, individual claims, final wallets, rejection atomicity and output optimality. It emits expected values, a schema-2 relations specification and an unfilled observation template. These are derived artifacts, not recorded execution.

For each row, the lead must independently obtain the implementation observation. Raw traces must include pre/post financial state, actual wallet and custody balances, operation inputs, committed status and actual output. Normalize implementation-specific fee storage to the stated exact entitlement formula. Compute rejection-preservation, rounding and reconciliation flags from those observed snapshots; never copy reference flags or trust a contract's self-reported success flag. Retain numerator/denominator evidence when reading rational state.

Pin and digest the generated reference operands before candidate execution. In the template, replace only the null observed cell; keep row number and reference operands fixed. The existing equal operator checks observed against the independently pinned expected operand. An incomplete template is intentionally not valid compare input. Missing trace fields, altered operands, omitted rejected operations or absent measurements block acceptance rather than count as matches.

## Clean and opposed source controls

Clean control: a separately authored implementation of this policy must produce all 64 matches and complete raw reconciliation evidence. Pin its source closure, compiler/settings, fixture, reference and recorder digests. No clean result has been observed here.

Opposed controls: use separate, clearly marked source variants with minimal reviewed diffs and unchanged fixture/reference/measurement ordering. Repricing all old X fees at B's entry must oppose postjoin_a_fee_x=10 and postjoin_b_fee_x=0. Repricing historical credit at A's exit must oppose postexit_a_fee_x=10 and postexit_a_fee_y=5. Crediting gross input to reserves must oppose reserve/conservation measurements. Incorrect reverse-weight arithmetic must oppose reverse_swap_out=628 and output optimality. Debiting before a rejected operation without rollback must oppose that operation's rejection-preservation flag. Paying another LP's claim must oppose individual wallet and entitlement measurements.

Each opposed control must actually execute the changed path and show the predicted mismatch or independently explained failure. Compilation failure or a recorder exception alone does not establish detection. Do not silently alter clean source or regenerate expectations to accommodate mutants. Keep control changes distinct from production-intended patches; the lead reviews source provenance and adjudicates each result.

## Interpretation

A mismatch is initially an observation, not automatically a source defect. Distinguish implementation defects from specification errors, recorder discrepancies and missing measurements. Revise a mistaken reference only through reviewed specification change and rerun controls. Passing this finite educational fixture is not production assurance or a general proof for all weighted pools.