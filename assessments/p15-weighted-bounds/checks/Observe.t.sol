// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {WeightedBounds} from "../contracts/WeightedBounds.sol";

contract ObserveWeighted {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        WeightedBounds pool = new WeightedBounds();
        emit Observation(1, pool.pairedReserve(12, 144, 12), 144, 144, 144);
        emit Observation(2, pool.pairedReserve(12, 144, 18), 144, 144, 324);
        uint256 required = pool.pairedReserve(9, 103, 13);
        emit Observation(3, required, 81, 103, 169);
        emit Observation(4, required * 169, 8450, 0, 0);
        emit Observation(5, (required - 1) * 169, 8281, 0, 0);
        emit Observation(6, pool.pairedReserve(type(uint64).max, type(uint64).max, type(uint64).max),
            type(uint64).max, 0, 0);
        (bool shrinking,) = address(pool).staticcall(abi.encodeCall(pool.pairedReserve, (14, 14, 13)));
        emit Observation(7, shrinking ? 1 : 0, 0, 0, 0);
        (bool empty,) = address(pool).staticcall(abi.encodeCall(pool.pairedReserve, (12, 0, 12)));
        emit Observation(8, empty ? 1 : 0, 0, 0, 0);
    }
}
