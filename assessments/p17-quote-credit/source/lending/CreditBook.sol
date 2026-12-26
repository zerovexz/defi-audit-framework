// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {QuotePolicy} from "../feeds/QuotePolicy.sol";

contract CreditBook {
    error AboveCreditCap();

    QuotePolicy public immutable policy;
    address public immutable borrower;
    uint128 public immutable collateral;
    uint256 public debt;

    constructor(QuotePolicy policy_, uint128 units) {
        policy = policy_;
        borrower = msg.sender;
        collateral = units;
    }

    function cap(uint64 tick) public view returns (uint256) {
        (uint256 valuation,) = policy.value(collateral, tick);
        return (valuation / 5) * 3 + ((valuation % 5) * 3) / 5;
    }

    function borrow(uint256 amount, uint64 tick) external {
        require(msg.sender == borrower && amount > 0);
        uint256 maximum = cap(tick);
        if (debt > maximum || amount > maximum - debt) revert AboveCreditCap();
        debt += amount;
    }
}
