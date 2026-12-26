// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import "../contracts/utils/math/Math.sol";

contract ObserveMath {
    event Observation(uint256 row, uint256 operation, uint256 a, uint256 b, uint256 c, uint256 result);

    function test_RecordObservations() external {
        uint256 max = type(uint256).max;
        emit Observation(1, 1, 3, 10, 0, Math.average(3, 10));
        emit Observation(2, 1, max, max - 1, 0, Math.average(max, max - 1));
        emit Observation(3, 2, 5, 13, 3, Math.mulDiv(5, 13, 3));
        emit Observation(4, 2, uint256(1) << 200, uint256(1) << 100, uint256(1) << 120,
                         Math.mulDiv(uint256(1) << 200, uint256(1) << 100, uint256(1) << 120));
        emit Observation(5, 3, 120, 0, 0, Math.sqrt(120));
        emit Observation(6, 3, max, 0, 0, Math.sqrt(max));
    }
}
