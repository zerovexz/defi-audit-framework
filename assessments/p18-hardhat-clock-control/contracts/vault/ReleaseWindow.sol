// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {TickRange} from "../shared/TickRange.sol";

contract ReleaseWindow {
    uint64 public immutable start;
    uint64 public immutable finish;
    uint256 public available;

    constructor(uint64 start_, uint64 finish_, uint256 amount) {
        require(start_ <= finish_);
        (start, finish, available) = (start_, finish_, amount);
    }

    function redeem(uint64 inspectedTick, uint256 amount) external {
        require(TickRange.contains(inspectedTick, start, finish) && amount <= available);
        available -= amount;
    }
    function ambientTick() external view returns (uint256) {
        return block.timestamp;
    }
}
