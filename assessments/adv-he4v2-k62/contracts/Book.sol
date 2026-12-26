// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[2] private wallets = [uint256(100), uint256(100)];
    uint256[2] private collateral = [uint256(60), uint256(90)];
    uint256[2] private debts;
    uint256 private cash = 200;

    function step(uint256 who, uint256 op, uint256 amount) external {
        require(who < 2 && amount >= 1 && amount <= 100 && op <= 2);
        if (op == 2) {
            uint256 held = collateral[who];
            require(amount <= held);
            uint256 left = held - amount;
            require(debts[who] <= left * 2 / 3);
            collateral[who] = left;
            return;
        }
        if (op == 1) {
            require(amount <= debts[who] && amount <= wallets[who]);
            wallets[who] -= amount;
            cash += amount;
            debts[who] -= amount;
            return;
        }
        uint256 resulting = debts[who] + amount;
        require(resulting <= 2 * collateral[who] / 3 && amount <= cash);
        debts[who] = resulting;
        cash -= amount;
        wallets[who] += amount;
    }

    function snapshot() external view returns (uint256[8] memory) {
        return [wallets[0], wallets[1], cash, debts[0], debts[1], collateral[0], collateral[1], uint256(0)];
    }
}
