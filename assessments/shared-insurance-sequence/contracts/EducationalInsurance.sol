// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @notice Synthetic integer settlement. Slots represent fixed, reviewed beneficiaries.
contract EducationalInsurance {
    uint64[3] private debt;
    uint256[3] private totalPaid;
    uint64[3] private lastPaid;
    uint64 public insurance;
    uint64 public epoch;
    uint256 private lifetimeLoss;
    uint256 private lifetimeFunding;
    address private immutable owner = msg.sender;

    function settle(uint64[3] calldata newLoss, uint64 newFunding) external {
        require(msg.sender == owner, "council");
        uint64[3] memory claims;
        uint64[3] memory paid;
        uint256 totalClaim;
        for (uint256 i = 0; i < 3; ++i) {
            claims[i] = debt[i] + newLoss[i];
            totalClaim += claims[i];
            lifetimeLoss += newLoss[i];
        }
        uint64 available = insurance + newFunding;
        uint256 spent = totalClaim < available ? totalClaim : available;
        if (spent != 0) {
            uint256[3] memory remainders;
            uint256 left = spent;
            for (uint256 i = 0; i < 3; ++i) {
                uint256 product = uint256(claims[i]) * spent;
                paid[i] = uint64(product / totalClaim);
                remainders[i] = product % totalClaim;
                left -= paid[i];
            }
            // An unawarded remainder is positive whenever a residual unit remains.
            for (uint256 slot = 0; slot < left; ++slot) {
                uint256 winner;
                for (uint256 i = 1; i < 3; ++i) {
                    if (remainders[i] > remainders[winner]) winner = i;
                }
                ++paid[winner];
                remainders[winner] = 0;
            }
        }
        for (uint256 i = 0; i < 3; ++i) {
            debt[i] = claims[i] - paid[i];
            totalPaid[i] += paid[i];
            lastPaid[i] = paid[i];
        }
        ++epoch;
        insurance = uint64(uint256(available) - spent);
        lifetimeFunding += newFunding;
    }

    function snapshot() external view returns (uint256[16] memory out) {
        out[0] = epoch;
        out[1] = insurance;
        for (uint256 i = 0; i < 3; ++i) {
            out[2 + i] = debt[i];
            out[5 + i] = totalPaid[i];
            out[8 + i] = lastPaid[i];
            out[13] += debt[i];
            out[14] += totalPaid[i];
        }
        out[11] = lifetimeLoss;
        out[12] = lifetimeFunding;
        out[15] = out[14] + insurance;
    }
}
