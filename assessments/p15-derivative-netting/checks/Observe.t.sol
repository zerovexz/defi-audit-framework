// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {MarginSettlement} from "../contracts/MarginSettlement.sol";

contract ObserveMargin {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        MarginSettlement net = new MarginSettlement(100, 25);
        net.settle(40, -25, 6);
        emit Observation(1, net.dueToTrader(), 140, 25, 6);
        emit Observation(2, net.insurance(), 25, 0, 0);
        MarginSettlement uncovered = new MarginSettlement(70, 12);
        uncovered.settle(-42, -39, 8);
        emit Observation(3, uncovered.dueToTrader(), 0, 0, 0);
        emit Observation(4, uncovered.insurance(), 0, 0, 0);
        emit Observation(5, uncovered.residualLoss(), 89, 70, 12);
        emit Observation(6, uncovered.residualLoss() + 12 + 70, 89, 0, 0);
        MarginSettlement covered = new MarginSettlement(70, 25);
        covered.settle(-42, -39, 8);
        emit Observation(7, covered.residualLoss(), 0, 0, 0);
        emit Observation(8, covered.insurance(), 25, 19, 0);
        MarginSettlement funding = new MarginSettlement(30, 8);
        funding.settle(-31, -2, -3);
        emit Observation(9, funding.dueToTrader(), 0, 0, 0);
        emit Observation(10, funding.insurance(), 8, 0, 0);
        (bool repeated,) = address(funding).call(abi.encodeCall(funding.settle, (10, 0, 0)));
        emit Observation(11, repeated ? 1 : 0, 0, 0, 0);
    }
}
