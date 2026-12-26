// SPDX-License-Identifier: MIT
pragma solidity 0.8.29;

import {ApprovedReserve, IncorrectExpectation} from "../src/Reserve.sol";

contract ObserveInstrumented {
    function test_CorrectSpecification() external {
        ApprovedReserve ledger = new ApprovedReserve();
        ledger.credit(4);
        require(ledger.available() == 4);
    }

    function test_IncorrectSpecificationRejected() external {
        IncorrectExpectation ledger = new IncorrectExpectation();
        (bool success,) = address(ledger).call(abi.encodeCall(ledger.credit, (4)));
        require(!success && ledger.available() == 0);
    }
}
