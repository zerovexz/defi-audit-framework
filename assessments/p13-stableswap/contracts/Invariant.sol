// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Invariant {
    // Two positive normalized reserves. The coefficient uses alpha = 4*A.
    function quote(uint64 x, uint64 y, uint16 amplification) external pure returns (uint256) {
        require(x > 0 && y > 0 && amplification > 0 && amplification <= 1_000);
        uint256 sum = uint256(x) + y;
        uint256 alpha = uint256(amplification) * 4;
        uint256 denominator = 4 * uint256(x) * y;
        uint256 d = sum;
        for (uint256 i = 0; i < 128; ++i) {
            uint256 power = d * d * d / denominator;
            uint256 next = (alpha * sum + 2 * power) * d / ((alpha - 1) * d + 3 * power);
            if (next == d || (next > d ? next - d : d - next) == 1) {
                return next;
            }
            d = next;
        }
        revert("quote did not converge");
    }
}
