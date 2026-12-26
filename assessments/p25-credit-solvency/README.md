# Composed credit solvency and closeout

A positive local quote uses one whole quote-cash unit per price tick. Primary and fallback feeds are independent and supplied by an authorized fixture actor. Eligibility requires age at most two and a bid-to-ask interval at most one. Every borrow or reduction in pledged collateral checks the same 60-percent floored bound. No quote is carried forward when both feeds are ineligible.

The buyer pays simulated quote cash for approved collateral in a controlled closeout. Settlement applies proceeds to principal, draws only necessary reserve cash, and credits any excess to the borrower. This package runs two funded ledgers with 100 debt, 25 reserve cash and 150 buyer cash. The reviewed surplus branch realizes 120. The reviewed shortfall branch realizes 60. The observations include aggregate quote-cash custody, uncommitted state, collateral delivery, and the final uncovered obligation.
