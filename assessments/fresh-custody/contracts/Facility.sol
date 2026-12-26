// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {CashLedger} from "./components/CashLedger.sol";
import {Borrower} from "./components/Borrower.sol";

contract Facility {
    CashLedger public immutable custody;
    Borrower private immutable borrower;
    address private immutable operator;
    uint256 public receiptSent;
    uint256 public receiptReturned;

    constructor() {
        operator = msg.sender;
        custody = new CashLedger();
        borrower = new Borrower(custody);
        custody.initialize(address(borrower));
    }

    function advance(uint256 amount, uint256 repayment) external {
        require(msg.sender == operator && amount > 0);
        uint256 sent = custody.sent();
        uint256 returned = custody.returned();
        uint256 initial = custody.balance(0);
        custody.pay(address(borrower), amount);
        borrower.repay(repayment);
        require(custody.balance(0) > initial);
        receiptSent = custody.sent() - sent;
        receiptReturned = custody.returned() - returned;
    }
}
