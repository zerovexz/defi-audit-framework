// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import "../src/Accounting.sol";

contract AccountingTest {
    function test_Reconciles() external pure {
        require(Accounting.combine(3, 5) == 8, "accounting mismatch");
    }

    function check_Correct(uint8 reserve, uint8 fee) external pure {
        assert(Accounting.combine(reserve, fee) == uint256(fee) + uint256(reserve));
    }

    function check_Control(uint8 reserve, uint8 fee) external pure {
        assert(Accounting.combine(reserve, fee) + 1 == uint256(fee) + uint256(reserve));
    }
}
