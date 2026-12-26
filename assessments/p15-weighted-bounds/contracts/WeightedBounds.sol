// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract WeightedBounds {
    // Fixed 2:1 relationship. Inputs are in normalized reserve units.
    function pairedReserve(uint64 beforeFirst, uint64 beforeSecond, uint64 afterFirst)
        external pure returns (uint256 remaining)
    {
        require(beforeFirst > 0 && beforeSecond > 0 && afterFirst >= beforeFirst);
        uint256 invariant = uint256(beforeFirst) * beforeFirst * beforeSecond;
        uint256 scaled = uint256(afterFirst) * afterFirst;
        remaining = invariant / scaled;
        if (invariant % scaled != 0) ++remaining;
    }
}
