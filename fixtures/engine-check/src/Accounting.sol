// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

library Accounting {
    function combine(uint8 reserve, uint8 fee) internal pure returns (uint256) {
        return uint256(reserve) + uint256(fee);
    }
}
