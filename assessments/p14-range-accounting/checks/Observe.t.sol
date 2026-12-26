// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {RangeAmounts} from "../contracts/RangeAmounts.sol";

contract ObserveRange {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        RangeAmounts quote = new RangeAmounts();
        (uint256 x, uint256 y) = quote.amounts(600, 1_000, 900, 2_000);
        emit Observation(1, x, 600_000, 1_000, 2_000_000);
        emit Observation(2, y, 0, 0, 0);
        (x, y) = quote.amounts(600, 1_000, 1_500, 2_000);
        emit Observation(3, x, 600_000, 500, 3_000_000);
        emit Observation(4, y, 600, 500, 1_000);
        (x, y) = quote.amounts(600, 1_000, 2_500, 2_000);
        emit Observation(5, x, 0, 0, 0);
        emit Observation(6, y, 600, 1_000, 1_000);
        (x, y) = quote.amounts(600, 1_000, 1_000, 2_000);
        emit Observation(7, x, 300, 0, 0);
        emit Observation(8, y, 0, 0, 0);
        (x, y) = quote.amounts(600, 1_000, 2_000, 2_000);
        emit Observation(9, x, 0, 0, 0);
        emit Observation(10, y, 600, 0, 0);
        (x, y) = quote.amounts(601, 1_000, 1_333, 2_000);
        emit Observation(11, x, 601_000, 667, 2_666_000);
        emit Observation(12, y, 601, 333, 1_000);
        (bool invalid,) = address(quote).staticcall(abi.encodeCall(quote.amounts, (600, 2_000, 1_500, 1_000)));
        emit Observation(13, invalid ? 1 : 0, 0, 0, 0);
    }
}
