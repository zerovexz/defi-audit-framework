// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[2] private wallet = [uint256(100), uint256(100)];
    uint256 private treasury;
    uint256[2] private credit;
    uint256[2] private weight = [uint256(1), uint256(1)];

    function step(uint256 who, uint256 op, uint256 amount) external {
        require(who < 2 && op < 3);
        require(amount >= 1 && amount <= 100);
        if (op == 1) {
            require(amount <= 9);
            weight[who] = amount;
            return;
        }
        if (op == 0) {
            require(wallet[who] >= amount);
            uint256 share = amount * weight[0] / (weight[0] + weight[1]);
            wallet[who] -= amount;
            treasury += amount;
            credit[0] += share;
            credit[1] += amount - share;
        } else {
            require(credit[who] >= amount && treasury >= amount);
            credit[who] -= amount;
            treasury -= amount;
            wallet[who] += amount;
        }
    }

    function snapshot() external view returns (uint256[8] memory) {
        return [wallet[0], wallet[1], treasury, credit[0], credit[1], weight[0], weight[1], uint256(0)];
    }
}
