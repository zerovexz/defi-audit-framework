// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import "../src/Vault.sol";

contract VaultTest {
    function testFloorMatchesProperty() external {
        FloorVault vault = new FloorVault();
        require(vault.preview(2) == 1, "floor property");
    }

    function testCeilingMatchesProperty() external {
        CeilingControl vault = new CeilingControl();
        require(vault.preview(2) == 1, "floor property");
    }

    function testCeilingControlReturnsTwo() external {
        CeilingControl vault = new CeilingControl();
        require(vault.preview(2) == 2, "control observation");
    }

    function testFloorConservesLedger() external {
        checkLedger(new FloorVault());
    }

    function testCeilingConservesLedger() external {
        checkLedger(new CeilingControl());
    }

    function checkLedger(VaultLedger vault) private {
        uint256 beforeAssets = vault.totalAssets();
        uint256 beforeShares = vault.totalShares();
        uint256 quote = vault.preview(2);
        uint256 minted = vault.deposit(2);
        require(vault.totalAssets() == beforeAssets + 2, "asset debit");
        require(minted == quote && vault.totalShares() == beforeShares + minted, "share debit");
    }
}
