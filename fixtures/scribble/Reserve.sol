// SPDX-License-Identifier: MIT
pragma solidity 0.8.29;

contract ApprovedReserve {
    uint256 public available;

    /// #if_succeeds available == old(available) + units;
    function credit(uint64 units) external {
        available += units;
    }
}

contract IncorrectExpectation {
    uint256 public available;

    /// #if_succeeds available == old(available) + units + 1;
    function credit(uint64 units) external {
        available += units;
    }
}
