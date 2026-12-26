// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {QueuedClaims, VestedReward} from "../contracts/QueuedClaims.sol";

contract ObserveClaims {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        QueuedClaims reserve = new QueuedClaims(100, 20);
        (bool foreign,) = address(reserve).call(abi.encodeCall(reserve.request, (5, false)));
        emit Observation(1, foreign ? 1 : 0, 0, 0, 0);
        emit Observation(2, reserve.tail(), 1, 0, 0);
        reserve.request(85, true);
        reserve.request(15, true);
        emit Observation(3, reserve.liabilities(), 85, 15, 0);
        (bool order,) = address(reserve).call(abi.encodeCall(reserve.settle, (2)));
        emit Observation(4, order ? 1 : 0, 0, 0, 0);
        (bool short,) = address(reserve).call(abi.encodeCall(reserve.settle, (1)));
        emit Observation(5, short ? 1 : 0, 0, 0, 0);
        emit Observation(6, reserve.amount(1), 85, 0, 0);
        reserve.replenish(20);
        reserve.settle(1);
        emit Observation(7, reserve.available(), 120, 85, 0);
        emit Observation(8, reserve.liabilities(), 100, 85, 0);
        reserve.settle(2);
        emit Observation(9, reserve.available(), 20, 0, 0);
        emit Observation(10, reserve.liabilities(), 0, 0, 0);
        emit Observation(11, reserve.head(), 3, 0, 0);

        VestedReward reward = new VestedReward(50, 20);
        (bool early,) = address(reward).call(abi.encodeCall(reward.claim, (19)));
        emit Observation(12, early ? 1 : 0, 0, 0, 0);
        emit Observation(13, reward.remaining(), 50, 0, 0);
        reward.claim(20);
        emit Observation(14, reward.paid(), 50, 0, 0);
        (bool duplicate,) = address(reward).call(abi.encodeCall(reward.claim, (21)));
        emit Observation(15, duplicate ? 1 : 0, 0, 0, 0);
        emit Observation(16, reward.remaining() + reward.paid(), 50, 0, 0);
    }
}
