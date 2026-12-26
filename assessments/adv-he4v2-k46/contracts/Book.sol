// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[2] private wallets = [uint256(100), uint256(100)];
    uint256 private cash;
    uint256[2] private claims;

    function step(uint256 who, uint256 op, uint256 amount) external {
        require(who < 2);
        require(op < 3 && amount > 0 && amount <= 100);
        if (op == 0) {
            require(wallets[who] >= amount);
            wallets[who] -= amount;
            claims[who] += amount;
            cash += amount;
        } else {
            require(claims[who] >= amount);
            claims[who] -= amount;
            if (op == 1) {
                require(cash >= amount);
                cash -= amount;
                wallets[who] += amount;
            } else {
                claims[1 - who] += amount;
            }
        }
    }

    function snapshot() external view returns (uint256[8] memory) {
        return [wallets[0], wallets[1], cash, claims[0], claims[1], uint256(0), uint256(0), uint256(0)];
    }
}
