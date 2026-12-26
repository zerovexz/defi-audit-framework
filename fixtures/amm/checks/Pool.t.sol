// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import "../contracts/PoolLedger.sol";

contract PoolTest {
    error UnexpectedAccounting();
    event Observation(uint256 row, uint256 amount, uint256 x, uint256 y, uint256 fees, uint256 out);

    function reconciles(PoolLedger pool, uint16 amount) private {
        uint256 beforeX = pool.x();
        uint256 beforeY = pool.y();
        uint256 beforeFees = pool.fees();
        uint256 out = pool.book(amount);
        uint256 expectedFee = uint256(amount) * 30 / 10_000;
        if (pool.x() - beforeX != amount - expectedFee || pool.fees() - beforeFees != expectedFee
            || beforeY - pool.y() != out || pool.x() * pool.y() < beforeX * beforeY) {
            revert UnexpectedAccounting();
        }
    }

    function testFuzz_Correct(uint16 first, uint16 second) external {
        PoolLedger pool = new PoolLedger(0);
        reconciles(pool, first);
        reconciles(pool, second);
    }

    function test_ReserveControl() external {
        reconciles(new PoolLedger(1), 1234);
    }

    function test_FeeControl() external {
        reconciles(new PoolLedger(2), 1234);
    }

    function test_RecordObservations() external {
        for (uint8 variant; variant < 3; ++variant) {
            PoolLedger pool = new PoolLedger(variant);
            uint256 out = pool.book(1234);
            emit Observation(variant * 2 + 1, 1234, pool.x(), pool.y(), pool.fees(), out);
            out = pool.book(321);
            emit Observation(variant * 2 + 2, 321, pool.x(), pool.y(), pool.fees(), out);
        }
    }
}
