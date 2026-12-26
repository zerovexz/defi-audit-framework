// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ExponentialNoError} from "../contracts/ExponentialNoError.sol";

contract ObserveFixedPoint is ExponentialNoError {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        Exp memory rate = Exp({mantissa: 125e14});
        emit Observation(1, mul_ScalarTruncate(rate, 100003), rate.mantissa, 100003, 1e18);
        emit Observation(2, mul_ScalarTruncate(Exp(0), 100003), 0, 100003, 1e18);
        emit Observation(3, truncate(Exp(5100000000000000000)), 5100000000000000000, 1, 1e18);
        emit Observation(4, mul_ScalarTruncate(rate, 100003) + 1, rate.mantissa, 100003, 1e18);
    }
}
