// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Delegation, ScheduledParameter} from "./Delegation.sol";

contract ReserveBook is ScheduledParameter {
    uint128 public reserve = 20;

    constructor(Delegation authority) ScheduledParameter(authority) {}

    function commit(uint128 value) internal override {
        require(value != 0);
        reserve = value;
    }
}
