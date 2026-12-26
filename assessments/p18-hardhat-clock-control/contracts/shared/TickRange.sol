// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

library TickRange {
    function contains(uint64 tick, uint64 start, uint64 finish) internal pure returns (bool) {
        return tick >= start && tick <= finish;
    }
}
