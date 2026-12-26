# Independent accounting/reference review

## Evidence and layout

Observed (supplied policy, not runtime): `specifications/financial/advanced-bridge-recovery.md:25` requires “exactly 29 fields”; line 27 specifies “eight fields each” and “finally 28 equals sum of amounts in status5”. Derived: indices 0–11 contribute 12 fields, receipt blocks start at 12 and 20 and contribute 16, and index 28 contributes one: 12 + 16 + 1 = 29. No count discrepancy identified.

Observed: line 29 requires “source wallet0 + wallet1 + escrow = 200” and “representation supply equals quarantine + active and never exceeds escrow”. Derived accounting: with receipt amount sums U for status1, Q for statuses2–3, A for status4, and B for status5, escrow E = U + Q + A + B. Representation supply Q + A excludes undelivered custody and burned release liability. Burn changes A to B without releasing E; redemption removes B and E together. Tentative invalidation removes Q, refunds E, and preserves receipt identity.

## Reference and fixtures

Derived from the supplied rules: `Reference` uses exact Python integers restricted to the admitted domain, rejects booleans as integer arguments, validates slot bounds before indexing, and commits only a checked trial state. Policy invariants are checked initially and after each operation; failures retain the complete original state. `replay` is stateful; use a fresh instance per scenario.

The 42 action decisions and complete snapshots are handwritten literals, independent of `Reference.apply` and `Reference.replay`. The fixture helper only copies and packages those literals. Local lead should compare reference replay against these expectations, then freeze fixtures before candidate execution. Reason strings describe reference decisions, not candidate revert data.

Derived control coverage, using one-based action numbers:

- Rollback action 11 removes delivered quarantine; omission changes accounting and full state.
- Finality action 5 rejects finalization at age one; early acceptance can preserve balance conservation yet violate semantics.
- Rollback action 13 resumes with invalidated receipt0 still seen; resetting seen changes full state even when a status guard blocks replay.
- Finality action 11 rejects redemption of an activated, unburned receipt. Compare acceptance and full state independently of any conservation result.

## Mathematical assumptions and limits

Observed: line 16 states “Finality truth is supplied by the trusted owner and not established by elapsed ticks.” Assumed trust is explicit: canonical truth and sufficient clock age are separate predicates. False canonical input remains rejected at age two.

Derived conditional bound: once canonical truth, sufficient age, and an unpaused route hold, `finalize` and `activate` reach active balance in two successful calls. This is not network liveness.

Observed: line 3 says “Reorganization after accepted finality is outside the assumption”. Prefinal invalidation is modeled rollback; postfinal reorganization is not reversible settlement here.

No candidate or execution measurements were supplied. No candidate source defect, recorder discrepancy, or production assurance is asserted. This advisory review contains no execution claim.
