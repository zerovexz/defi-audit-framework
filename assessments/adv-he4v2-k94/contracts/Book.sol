// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[2] private balances = [uint256(100), uint256(100)];
    uint256[2] private credits;
    uint256[2] private weights = [uint256(1), uint256(1)];
    uint256 private treasury;

    function step(uint256 who, uint256 op, uint256 amount) external {
        require(amount > 0 && amount <= 100);
        require(op < 3 && who < 2);
        if (op == 0) {
            require(balances[who] >= amount);
            uint256 right = amount * weights[1] / (weights[0] + weights[1]);
            balances[who] -= amount;
            treasury += amount;
            credits[0] += amount - right;
            credits[1] += right;
        } else if (op == 1) {
            require(amount <= 9);
            weights[who] = amount;
        } else {
            require(amount <= credits[who]);
            require(amount <= treasury);
            balances[who] += amount;
            treasury -= amount;
            credits[who] -= amount;
        }
    }

    function snapshot() external view returns (uint256[8] memory s) {
        s[0] = balances[0]; s[1] = balances[1]; s[2] = treasury;
        s[3] = credits[0]; s[4] = credits[1];
        s[5] = weights[0]; s[6] = weights[1];
    }
}
