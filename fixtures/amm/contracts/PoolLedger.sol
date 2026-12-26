// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

// Integer accounting fixture. No tokens, transfers, or external calls.
contract PoolLedger {
    uint256 public x = 1_000_000;
    uint256 public y = 2_000_000;
    uint256 public fees;
    uint8 private immutable control;

    constructor(uint8 variant) {
        control = variant;
    }

    function book(uint16 amount) external returns (uint256 out) {
        uint256 fee = uint256(amount) * 30 / 10_000;
        uint256 net = amount - fee;
        out = y * net / (x + net);
        x += net + (control == 1 ? 1 : 0);
        y -= out;
        fees += fee + (control == 2 ? 1 : 0);
    }
}
