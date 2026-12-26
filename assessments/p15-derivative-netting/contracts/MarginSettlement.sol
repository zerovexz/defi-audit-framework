// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract MarginSettlement {
    address public immutable operator = msg.sender;
    uint64 public immutable margin;
    uint64 public insurance;
    uint256 public dueToTrader;
    uint256 public residualLoss;
    bool public closed;

    constructor(uint64 initialMargin, uint64 initialInsurance) {
        margin = initialMargin;
        insurance = initialInsurance;
    }

    function settle(int64 firstPnl, int64 secondPnl, int64 fundingPaid) external {
        require(msg.sender == operator && !closed);
        int256 endingEquity = int256(uint256(margin)) + firstPnl + secondPnl - fundingPaid;
        closed = true;
        if (endingEquity >= 0) {
            dueToTrader = uint256(endingEquity);
        } else {
            uint256 deficit = uint256(-endingEquity);
            uint64 applied = deficit > insurance ? insurance : uint64(deficit);
            insurance -= applied;
            residualLoss = deficit - applied;
        }
    }
}
