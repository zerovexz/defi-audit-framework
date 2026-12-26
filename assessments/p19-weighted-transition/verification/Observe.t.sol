// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {WeightedPool} from "../src/pool/WeightedPool.sol";

contract RecordWeightedTransition {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        WeightedPool pool = new WeightedPool(1000, 1000, 1000);
        emit Observation(1, pool.swap(107, 169), 1000, 1000, 97);
        emit Observation(2, pool.reserveIn(), 1107, 10, 0);
        emit Observation(3, pool.reserveOut(), 1000, 169, 0);
        emit Observation(4, pool.feesAccrued(), 107, 1000, 10_000);
        emit Observation(5, pool.firstLp(), 10, 3, 5);
        emit Observation(6, pool.secondLp(), 10, 6, 0);
        emit Observation(7, pool.custodyIn(), 1000, 107, 0);

        emit Observation(8, pool.swap(49, 64), 1097, 831, 45);
        emit Observation(9, pool.feesAccrued(), 10, 4, 0);
        emit Observation(10, pool.firstLp(), 6, 2, 0);
        emit Observation(11, pool.secondLp(), 4, 2, 0);
        emit Observation(12, pool.reserveIn(), 1097, 45, 0);
        emit Observation(13, pool.reserveOut(), 831, 64, 0);
        emit Observation(14, pool.custodyIn(), 1107, 49, 0);

        (bool accepted,) = address(pool).call(abi.encodeCall(pool.swap, (uint64(49), 1000)));
        emit Observation(15, accepted ? 1 : 0, 0, 0, 0);
        emit Observation(16, pool.reserveIn(), 1142, 0, 0);
        emit Observation(17, pool.reserveOut(), 767, 0, 0);
        emit Observation(18, pool.feesAccrued(), 14, 0, 0);
        emit Observation(19, pool.firstLp(), 8, 0, 0);
        emit Observation(20, pool.secondLp(), 6, 0, 0);
        emit Observation(21, pool.custodyIn(), 1156, 0, 0);

        WeightedPool noFee = new WeightedPool(2, 9, 0);
        emit Observation(22, noFee.swap(1, 5), 2, 9, 1);
        emit Observation(23, noFee.feesAccrued(), 0, 0, 0);
    }
}
