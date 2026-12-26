// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {CashLedger} from "./CashLedger.sol";

contract Borrower {
    CashLedger private immutable cash;
    address private immutable facility;

    constructor(CashLedger ledger) {
        cash = ledger;
        facility = msg.sender;
    }

    function repay(uint256 amount) external {
        require(msg.sender == facility);
        cash.pay(facility, amount);
    }
}
