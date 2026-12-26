# Local recovery and withdrawal settlement

The approved local clock uses fixture ticks. Both credit and withdrawal consult the same dependency. An outage, unsuccessful dependency read, future recovery time or ticks at or before the five-tick grace boundary fail closed. The withdrawal receiver records callback-visible ledger values and lock state. Settlement uses one synthetic uint64 asset without ERC-20 behavior.

The final observation deliberately alters one measurement after a legitimate configuration update. It calibrates the evidence reviewer separately from the implementation observations. Reviewed OpenZeppelin sources are pinned in the manifest and retain their upstream license.
