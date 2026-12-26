// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract RangeAmounts {
    uint256 private constant SCALE = 1_000;

    function amounts(uint96 liquidity, uint32 lower, uint32 spot, uint32 upper)
        external pure returns (uint256 assetX, uint256 assetY)
    {
        require(lower > 0 && spot > 0 && upper > lower && liquidity > 0);
        uint256 price = spot;
        if (price < lower) price = lower;
        if (price > upper) price = upper;
        assetX = uint256(liquidity) * SCALE * (upper - price) / (uint256(upper) * price);
        assetY = uint256(liquidity) * (price - lower) / SCALE;
    }
}
