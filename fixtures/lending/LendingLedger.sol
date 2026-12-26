// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @dev Project-owned synthetic integer ledger. No token, assets, external calls or market inputs.
contract LendingLedger {
    uint256 public debt = 1_000_000;
    uint256 public reserves;
    uint256 public supplierInterest;
    uint256 public accruals;
    uint8 private immutable variant;

    constructor(uint8 control) {
        variant = control;
    }

    function accrue(uint16 rate, uint16 reserveCut) external {
        require(rate <= 2000 && reserveCut <= 10_000);
        uint256 interest = debt * rate / 10_000;
        uint256 reserveShare = interest * reserveCut / 10_000;
        ++accruals;
        // Two independent bookkeeping controls, each active only on transition two.
        debt += interest + (variant == 1 && accruals == 2 ? 1 : 0);
        reserves += reserveShare + (variant == 2 && accruals == 2 ? 1 : 0);
        supplierInterest += interest - reserveShare;
    }
}
