// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @dev Integer accounting fixture. No token, privileged role, or external call.
abstract contract VaultLedger {
    uint256 public totalAssets = 3;
    uint256 public totalShares = 2;

    function preview(uint256 assets) public view virtual returns (uint256);

    function deposit(uint256 assets) external returns (uint256 shares) {
        shares = preview(assets);
        totalAssets += assets;
        totalShares += shares;
    }
}

contract FloorVault is VaultLedger {
    function preview(uint256 assets) public view override returns (uint256) {
        return assets * totalShares / totalAssets;
    }
}

// Deliberate specification mismatch for the rounding test.
contract CeilingControl is VaultLedger {
    function preview(uint256 assets) public view override returns (uint256) {
        return (assets * totalShares + totalAssets - 1) / totalAssets;
    }
}
