# Quote-backed credit through funding failure and recovery

This local Solidity fixture extends the Phase 17 pinned quote policy into separately observable funding and loss accounting. One borrower draws 120 quote units against 100 base units. The supplied synthetic clock makes the original quote stale and selects the eligible fallback on retry. An offline funding dependency rejects the earlier draw. Coverage is limited to this one draw, zero liquidation proceeds, 35 ring-fenced reserve units, and a 27-unit separate recovery wallet.

After charge-off, the lender holds 115 cash units and carries 85 uncovered units. The recovery transfers 27 into lender cash and leaves 58 uncovered. The borrower keeps the original 120 units. The independent model checks both principal allocation and total cash conservation. Failed and repeated calls have explicit observations. Fees, interest, external tokens, and trustworthy deployed time require separate evidence.
