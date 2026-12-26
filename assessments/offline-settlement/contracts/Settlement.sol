// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Allocation} from "./math/Allocation.sol";

contract Settlement {
    uint256 private constant BPS = 10_000;

    function read(
        uint64 pool,
        uint64[3] calldata weights,
        uint64 principal,
        uint16 feeBps,
        uint64 debt,
        uint64 collateral,
        uint64 stressedPriceBps
    ) external pure returns (uint256[9] memory out) {
        require(feeBps <= BPS && stressedPriceBps <= BPS, "basis points");
        uint256 totalWeight = uint256(weights[0]) + weights[1] + weights[2];
        require(totalWeight != 0, "total weight");
        uint256 distributed;
        for (uint256 index = 0; index < weights.length; ++index) {
            uint256 share = Allocation.floor(pool, weights[index], totalWeight);
            out[index] = share;
            distributed += share;
        }
        out[3] = uint256(pool) - distributed;
        out[4] = uint256(principal) + Allocation.ceil(principal, feeBps, BPS);
        out[5] = Allocation.floor(collateral, stressedPriceBps, BPS);
        out[6] = debt < out[5] ? debt : out[5];
        out[7] = uint256(debt) - out[6];
        out[8] = out[5] - out[6];
    }
}
