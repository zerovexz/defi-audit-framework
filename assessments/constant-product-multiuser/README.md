# Constant-product LP settlement

This project-owned fixture observes two vanilla ERC20 LPs and one trader through six fixed transitions. Swap fees are segregated from reserves and entitlement is earned at swap time. The recorder checks a separate arithmetic recurrence and an external grader checks all 64 frozen values.

OpenZeppelin source and its license are carried byte-for-byte from the approved Astra vault fixture. Use the existing pinned local Solidity and Forge package runner.
