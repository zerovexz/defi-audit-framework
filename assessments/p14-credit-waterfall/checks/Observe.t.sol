// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Closeout} from "../contracts/Closeout.sol";

contract ObserveCloseout {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        Closeout surplus = new Closeout(100, 50, 20);
        surplus.settle(240);
        emit Observation(1, surplus.borrowerCredit(), 120, 100, 0);
        emit Observation(2, surplus.reserve(), 20, 0, 0);
        emit Observation(3, surplus.uncovered(), 0, 0, 0);
        Closeout insured = new Closeout(100, 50, 30);
        insured.settle(160);
        emit Observation(4, insured.reserve(), 30, 20, 0);
        emit Observation(5, insured.uncovered(), 0, 0, 0);
        Closeout shortfall = new Closeout(100, 57, 14);
        shortfall.settle(139);
        emit Observation(6, shortfall.reserve(), 0, 0, 0);
        emit Observation(7, shortfall.uncovered(), 100, 79, 14);
        emit Observation(8, shortfall.uncovered() + 79 + 14, 100, 0, 0);
        (bool twice,) = address(shortfall).call(abi.encodeCall(shortfall.settle, (140)));
        emit Observation(9, twice ? 1 : 0, 0, 0, 0);
        Closeout missing = new Closeout(9, 2, 5);
        (bool zeroPrice,) = address(missing).call(abi.encodeCall(missing.settle, (0)));
        emit Observation(10, zeroPrice ? 1 : 0, 0, 0, 0);
        emit Observation(11, missing.closed() ? 1 : 0, 0, 0, 0);
        emit Observation(12, missing.reserve(), 5, 0, 0);
    }
}
