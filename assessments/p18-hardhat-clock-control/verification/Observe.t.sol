// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ReleaseWindow} from "../contracts/vault/ReleaseWindow.sol";

contract ObserveReleaseWindow {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        ReleaseWindow reserve = new ReleaseWindow(10, 20, 50);
        (bool early,) = address(reserve).call(abi.encodeCall(reserve.redeem, (9, 2)));
        emit Observation(1, early ? 1 : 0, 0, 0, 0);
        emit Observation(2, reserve.available(), 50, 0, 0);
        reserve.redeem(10, 7);
        emit Observation(3, reserve.available(), 43, 0, 0);
        reserve.redeem(20, 13);
        emit Observation(4, reserve.available(), 30, 0, 0);
        (bool late,) = address(reserve).call(abi.encodeCall(reserve.redeem, (21, 2)));
        emit Observation(5, late ? 1 : 0, 0, 0, 0);
        emit Observation(6, reserve.available(), 30, 0, 0);
    }
}
