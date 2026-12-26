// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Invariant} from "../contracts/Invariant.sol";

contract ObserveQuotes {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        Invariant pool = new Invariant();
        emit Observation(1, pool.quote(200, 200, 25), 200, 200, 25);
        emit Observation(2, pool.quote(800, 200, 25), 800, 200, 25);
        emit Observation(3, pool.quote(200, 800, 25), 200, 800, 25);
        emit Observation(4, pool.quote(20_000, 1_000, 4), 20_000, 1_000, 4);
        emit Observation(5, pool.quote(1_000_000, 999_995, 500), 1_000_000, 999_995, 500);
        emit Observation(6, pool.quote(type(uint64).max, type(uint64).max, 1_000),
            type(uint64).max, type(uint64).max, 1_000);
        (bool empty,) = address(pool).staticcall(abi.encodeCall(pool.quote, (0, 1_000, 25)));
        emit Observation(7, empty ? 1 : 0, 0, 0, 0);
        (bool invalid,) = address(pool).staticcall(abi.encodeCall(pool.quote, (1_000, 1_000, 0)));
        emit Observation(8, invalid ? 1 : 0, 0, 0, 0);
        emit Observation(9, pool.quote(800, 200, 25) + 10, 800, 200, 25);
    }
}
