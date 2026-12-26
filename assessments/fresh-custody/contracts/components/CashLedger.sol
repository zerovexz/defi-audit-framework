// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract CashLedger {
    mapping(address => uint256) private wallets;
    address private immutable facility;
    address private borrower;
    uint256 public sent;
    uint256 public returned;

    constructor() { facility = msg.sender; }

    function initialize(address counterparty) external {
        require(msg.sender == facility && borrower == address(0) && counterparty != address(0));
        borrower = counterparty;
        wallets[facility] = 100;
        wallets[borrower] = 20;
    }

    function pay(address recipient, uint256 amount) external {
        require((msg.sender == facility && recipient == borrower)
                || (msg.sender == borrower && recipient == facility));
        wallets[msg.sender] -= amount;
        wallets[recipient] += amount;
        if (msg.sender == facility) sent += amount;
        else returned += amount;
    }

    function balance(uint256 slot) external view returns (uint256) {
        require(slot < 2);
        return wallets[slot == 0 ? facility : borrower];
    }
}
