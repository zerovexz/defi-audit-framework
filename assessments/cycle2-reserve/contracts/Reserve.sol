// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Reserve {
    address public immutable operator = msg.sender;
    uint256 public cash = 90;
    uint256 public liability = 60;
    uint256 public paid;

    function pay(uint256 amount) external {
        require(msg.sender == operator && amount > 0 && amount <= liability, "payment policy");
        liability -= amount;
        cash -= amount;
        paid += amount;
    }
}
