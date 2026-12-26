// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

library WeightedQuote {
    function output(uint256 x, uint256 y, uint256 nextX) internal pure returns (uint256) {
        uint256 invariant = x * x * y;
        uint256 scale = nextX * nextX;
        // Round the retained reserve up so the charged output rounds down.
        uint256 retained = (invariant - 1) / scale + 1;
        return y - retained;
    }
}
