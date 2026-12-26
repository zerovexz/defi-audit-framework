// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

library Allocation {
    function floor(uint64 value, uint64 weight, uint256 denominator) internal pure returns (uint256) {
        return uint256(value) * weight / denominator;
    }

    function ceil(uint64 value, uint64 weight, uint256 denominator) internal pure returns (uint256) {
        uint256 numerator = uint256(value) * weight;
        return numerator / denominator + (numerator % denominator == 0 ? 0 : 1);
    }
}
