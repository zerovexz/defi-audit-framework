// SPDX-License-Identifier: AGPL-3.0
pragma solidity 0.8.30;

// Adapted from prop_convertToShares and prop_convertToAssets in a16z/erc4626-tests,
// ac485460e014f22807c1ff687e0b4dc3af96ee40. Uses only the prank cheatcode.
import {IERC4626} from "../lib/openzeppelin/interfaces/IERC4626.sol";

interface PrankVm {
    function prank(address sender) external;
}

abstract contract ConvertProperties {
    PrankVm private constant vm = PrankVm(address(uint160(uint256(keccak256("hevm cheat code")))));

    function compareQuotes(IERC4626 vault, address first, address second, uint256 amount)
        internal returns (uint256 sharesFirst, uint256 sharesSecond, uint256 assetsFirst, uint256 assetsSecond)
    {
        vm.prank(first);
        sharesFirst = vault.convertToShares(amount);
        vm.prank(second);
        sharesSecond = vault.convertToShares(amount);
        vm.prank(first);
        assetsFirst = vault.convertToAssets(amount);
        vm.prank(second);
        assetsSecond = vault.convertToAssets(amount);
    }
}
