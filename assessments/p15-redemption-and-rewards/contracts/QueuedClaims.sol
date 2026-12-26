// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract QueuedClaims {
    address public immutable operator = msg.sender;
    uint64 public available;
    uint64 public immutable reserveFloor;
    uint64 public liabilities;
    uint64 public head = 1;
    uint64 public tail = 1;
    mapping(uint64 => uint64) public amount;

    constructor(uint64 liquid, uint64 floor) {
        require(liquid >= floor);
        available = liquid;
        reserveFloor = floor;
    }

    modifier onlyOperator() {
        require(msg.sender == operator);
        _;
    }

    function request(uint64 units, bool eligibleDenomination) external onlyOperator {
        require(eligibleDenomination && units > 0);
        amount[tail++] = units;
        liabilities += units;
    }

    function replenish(uint64 approvedLiquidUnits) external onlyOperator {
        available += approvedLiquidUnits;
    }

    function settle(uint64 claim) external onlyOperator {
        require(claim == head && amount[claim] > 0 && amount[claim] <= available - reserveFloor);
        uint64 paid = amount[claim];
        delete amount[head++];
        available -= paid;
        liabilities -= paid;
    }
}

contract VestedReward {
    address public immutable owner = msg.sender;
    uint64 public immutable unlock;
    uint64 public funded;
    uint64 public remaining;
    uint64 public paid;

    constructor(uint64 amount, uint64 unlockTick) {
        funded = amount;
        remaining = amount;
        unlock = unlockTick;
    }

    function claim(uint64 tick) external {
        require(msg.sender == owner && tick >= unlock && remaining > 0);
        paid = remaining;
        remaining = 0;
    }
}
