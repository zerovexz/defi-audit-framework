// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {IERC20} from "./oz/token/ERC20/IERC20.sol";
import {ERC20 as OpenZeppelinToken} from "./oz/token/ERC20/ERC20.sol";
import {ERC4626 as OpenZeppelinVault} from "./oz/token/ERC20/extensions/ERC4626.sol";
import {ERC20 as SolmateToken} from "./solmate/tokens/ERC20.sol";
import {ERC4626 as SolmateVault} from "./solmate/tokens/ERC4626.sol";

contract OpenZeppelinFixtureAsset is OpenZeppelinToken {
    constructor() OpenZeppelinToken("Reference Asset", "REF") {
        _mint(msg.sender, 1000);
    }
}

contract OpenZeppelinFixtureVault is OpenZeppelinVault {
    constructor(IERC20 referenceAsset)
        OpenZeppelinToken("Reference Shares", "RSH") OpenZeppelinVault(referenceAsset) {}

    function _decimalsOffset() internal pure override returns (uint8) {
        return 1;
    }
}

contract SolmateFixtureAsset is SolmateToken {
    constructor() SolmateToken("Comparison Asset", "CMP", 18) {
        _mint(msg.sender, 1000);
    }
}

contract SolmateFixtureVault is SolmateVault {
    constructor(SolmateToken referenceAsset) SolmateVault(referenceAsset, "Comparison Shares", "CSH") {}

    function totalAssets() public view override returns (uint256) {
        return asset.balanceOf(address(this));
    }
}
