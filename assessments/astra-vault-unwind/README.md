# Bounded vault strategy unwind

This project-owned Solidity fixture verifies ordinary withdrawals from a two-reserve accounting vault. Minted shares match deposited asset units one for one. The asset is a plain OpenZeppelin ERC20 with zero decimals. Alice deposits 60, Bob deposits 40, and the operator places 70 units in timestamp-locked strategy custody. The opening liquid reserve holds 30. The two custody contracts are controlled by the local vault.

Liquid-only withdrawals can use the buffer. Withdrawals that include the term reserve may use it from timestamp 200, after applying any available liquid buffer first. Failed withdrawals preserve both custody balances, both ownership balances and the share supply. The observer records these balances after each funded, refused and final withdrawal.

The package covers an isolated, no-yield, no-fee, one-to-one financial accounting fixture with two depositors and a fixture clock. Yield pricing, loss realization, rebasing, generalized ERC-4626 behavior and asynchronous settlement lie outside its declared scope.

The five imported OpenZeppelin files are byte-identical to the already pinned 5.4.0 sources used in the Phase 24 vault comparison. See the retained MIT notice in OZ-LICENSE.
