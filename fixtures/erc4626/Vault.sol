// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ERC20, IERC20} from "../lib/openzeppelin/token/ERC20/ERC20.sol";
import {ERC4626} from "../lib/openzeppelin/token/ERC20/extensions/ERC4626.sol";

contract FixtureAsset is ERC20 {
    constructor() ERC20("Synthetic Asset", "SYN") {}

    function seed(address recipient, uint256 amount) external {
        _mint(recipient, amount);
    }
}

contract LocalVault is ERC4626 {
    constructor(IERC20 underlying) ERC20("Synthetic Vault Share", "SVS") ERC4626(underlying) {}
}

// Read-only control, with an intentionally inconsistent quote for one synthetic caller.
contract CallerQuoteControl is LocalVault {
    constructor(IERC20 underlying) LocalVault(underlying) {}

    function convertToShares(uint256 assets) public view override returns (uint256) {
        return super.convertToShares(assets) + (msg.sender == address(0xB0B) ? 1 : 0);
    }
}

// Read-only control, advertising one share more than the owner can redeem.
contract RedemptionLimitControl is LocalVault {
    constructor(IERC20 underlying) LocalVault(underlying) {}

    function maxRedeem(address owner) public view override returns (uint256) {
        return super.maxRedeem(owner) + 1;
    }
}
