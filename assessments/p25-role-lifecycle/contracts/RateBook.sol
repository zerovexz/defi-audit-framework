// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Delegation, ScheduledParameter} from "./Delegation.sol";

contract RateBook is ScheduledParameter {
    uint128 public rate = 2;

    constructor(Delegation authority) ScheduledParameter(authority) {}

    function commit(uint128 value) internal override {
        require(value <= 10_000);
        rate = value;
    }
}
