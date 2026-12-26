// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[2] private wallets;
    uint256[2] private claims;
    uint256 private cash;

    constructor() {
        wallets[0] = 100;
        wallets[1] = 100;
    }

    function step(uint256 who, uint256 op, uint256 amount) external {
        require(op <= 2);
        require(who == 0 || who == 1);
        require(amount > 0 && amount <= 100);
        if (op == 2) {
            require(amount <= claims[who]);
            claims[who] -= amount;
            claims[1 - who] += amount;
            return;
        }
        if (op == 0) {
            require(amount <= wallets[who]);
            wallets[who] -= amount;
            cash += amount;
            claims[who] += amount;
            return;
        }
        require(amount <= cash && amount <= claims[who]);
        cash -= amount;
        claims[who] -= amount;
        wallets[1 - who] += amount;
    }

    function snapshot() external view returns (uint256[8] memory s) {
        s[0] = wallets[0]; s[1] = wallets[1];
        s[2] = cash; s[3] = claims[0]; s[4] = claims[1];
    }
}
