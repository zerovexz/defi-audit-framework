// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {LocalEscrow, LocalDestination} from "../contracts/LocalSettlement.sol";

contract ObserveSettlement {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        bytes32 lane = keccak256("isolated-lane");
        bytes32 asset = keccak256("synthetic-asset");
        LocalEscrow escrow = new LocalEscrow(lane, asset);
        LocalDestination dst = new LocalDestination(escrow);
        escrow.deposit(7);
        escrow.deposit(5);
        emit Observation(1, escrow.escrow(), 7, 5, 0);
        emit Observation(2, accepted(dst, lane, asset, 2, 5, true), 0, 0, 0);
        emit Observation(3, accepted(dst, lane, asset, 1, 7, false), 0, 0, 0);
        emit Observation(4, accepted(dst, lane, keccak256("other"), 1, 7, true), 0, 0, 0);
        emit Observation(5, accepted(dst, keccak256("other"), asset, 1, 7, true), 0, 0, 0);
        emit Observation(6, accepted(dst, lane, asset, 1, 6, true), 0, 0, 0);
        emit Observation(7, dst.supply(), 0, 0, 0);
        dst.settle(lane, asset, 1, 7, true);
        emit Observation(8, dst.supply(), 7, 0, 0);
        emit Observation(9, accepted(dst, lane, asset, 1, 7, true), 0, 0, 0);
        dst.settle(lane, asset, 2, 5, true);
        emit Observation(10, dst.supply(), 7, 5, 0);
        emit Observation(11, dst.nextReceipt(), 3, 0, 0);
    }

    function accepted(
        LocalDestination dst, bytes32 lane, bytes32 asset, uint32 receipt, uint32 units, bool finalFlag
    ) private returns (uint256) {
        (bool success,) = address(dst).call(abi.encodeCall(dst.settle, (lane, asset, receipt, units, finalFlag)));
        return success ? 1 : 0;
    }
}
