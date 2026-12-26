// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract LocalMark {
    uint256 public immutable mark;
    uint256 public immutable round;

    constructor(uint256 initialMark, uint256 initialRound) {
        mark = initialMark;
        round = initialRound;
    }
}
