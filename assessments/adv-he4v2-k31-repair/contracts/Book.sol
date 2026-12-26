// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[2] private wallet;
    uint256 private cash = 200;
    uint256[2] private debt;
    uint256[2] private collateral;

    constructor() {
        wallet = [uint256(100), uint256(100)];
        collateral = [uint256(60), uint256(90)];
    }

    function step(uint256 who, uint256 op, uint256 amount) external {
        require(amount != 0 && amount <= 100);
        require(who <= 1);
        require(op < 3);
        if (op == 0) {
            uint256 next = debt[who] + amount;
            require(next <= (collateral[who] * 2) / 3);
            require(cash >= amount);
            debt[who] = next;
            cash -= amount;
            wallet[who] += amount;
        } else if (op == 1) {
            require(debt[who] >= amount && wallet[who] >= amount);
            debt[who] -= amount;
            wallet[who] -= amount;
            cash += amount;
        } else {
            require(collateral[who] >= amount);
            uint256 remaining = collateral[who] - amount;
            require(debt[who] <= (remaining * 2) / 3);
            collateral[who] = remaining;
        }
    }

    function snapshot() external view returns (uint256[8] memory s) {
        s[0] = wallet[0]; s[1] = wallet[1]; s[2] = cash;
        s[3] = debt[0]; s[4] = debt[1];
        s[5] = collateral[0]; s[6] = collateral[1];
    }
}
