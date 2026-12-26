// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "../contracts/Reserve.sol";

contract ObserveReserve {
    event Observation(uint256 row, uint256 value, uint256 a, uint256 b, uint256 c);
    uint256 private row;

    function record(uint256 value) private { emit Observation(++row, value, 0, 0, 0); }

    function snapshot(Reserve reserve) private {
        record(reserve.cash()); record(reserve.liability()); record(reserve.paid());
    }

    function test_RecordObservations() external {
        Reserve reserve = new Reserve();
        snapshot(reserve);
        reserve.pay(25);
        snapshot(reserve);
        (bool accepted,) = address(reserve).call(abi.encodeCall(reserve.pay, (36)));
        record(accepted ? 1 : 0);
        snapshot(reserve);
    }
}
