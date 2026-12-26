// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {WeightedQuote} from "../math/WeightedQuote.sol";

contract WeightedPool {
    uint256 public reserveIn;
    uint256 public reserveOut;
    uint256 public custodyIn;
    uint256 public feesAccrued;
    uint256 public firstLp;
    uint256 public secondLp;
    uint256 public immutable feeBps;

    constructor(uint64 x, uint64 y, uint16 fee) {
        require(x > 0 && y > 0 && fee <= 1000);
        (reserveIn, reserveOut, custodyIn, feeBps) = (x, y, x, fee);
    }

    function swap(uint64 amount, uint256 minimumOut) external returns (uint256 out) {
        require(amount > 0);
        uint256 fee = uint256(amount) * feeBps / 10_000;
        uint256 nextIn = reserveIn + amount - fee;
        require(nextIn <= type(uint64).max);
        out = WeightedQuote.output(reserveIn, reserveOut, nextIn);
        require(out >= minimumOut);

        uint256 firstAllocation = fee * 3 / 5;
        reserveIn = nextIn;
        reserveOut -= out;
        custodyIn += amount;
        feesAccrued += fee;
        firstLp += firstAllocation;
        secondLp += fee - firstAllocation;
    }
}
