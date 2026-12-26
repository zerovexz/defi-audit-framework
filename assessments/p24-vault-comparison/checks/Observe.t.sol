// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {
    OpenZeppelinFixtureAsset, OpenZeppelinFixtureVault, SolmateFixtureAsset, SolmateFixtureVault
} from "../contracts/VaultPair.sol";

interface LocalAsset {
    function approve(address spender, uint256 amount) external returns (bool);
    function transfer(address receiver, uint256 amount) external returns (bool);
}

interface LocalVault {
    function totalAssets() external view returns (uint256);
    function totalSupply() external view returns (uint256);
    function previewDeposit(uint256 assets) external view returns (uint256);
    function previewWithdraw(uint256 assets) external view returns (uint256);
    function previewRedeem(uint256 shares) external view returns (uint256);
    function deposit(uint256 assets, address receiver) external returns (uint256);
    function withdraw(uint256 assets, address receiver, address owner) external returns (uint256);
    function redeem(uint256 shares, address receiver, address owner) external returns (uint256);
}

contract ObserveVaultComparison {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);
    uint256 private row;

    function test_RecordObservations() external {
        OpenZeppelinFixtureAsset firstAsset = new OpenZeppelinFixtureAsset();
        OpenZeppelinFixtureVault firstVault = new OpenZeppelinFixtureVault(firstAsset);
        recordScenario(LocalAsset(address(firstAsset)), LocalVault(address(firstVault)), 1000, 90, 91, 30);
        SolmateFixtureAsset secondAsset = new SolmateFixtureAsset();
        SolmateFixtureVault secondVault = new SolmateFixtureVault(secondAsset);
        recordScenario(LocalAsset(address(secondAsset)), LocalVault(address(secondVault)), 100, 9, 10, 3);
    }

    function recordScenario(
        LocalAsset asset, LocalVault vault, uint256 initial, uint256 minted, uint256 burned, uint256 redeemed
    ) private {
        require(asset.approve(address(vault), 200));
        vault.deposit(100, address(this));
        require(asset.transfer(address(vault), 11));
        uint256 beforeAssets = vault.totalAssets();
        uint256 beforeShares = vault.totalSupply();
        record(vault.previewDeposit(10), minted);
        record(vault.deposit(10, address(this)), minted);
        record(beforeAssets, 111);
        record(vault.totalAssets(), 121);
        record(beforeShares, initial);
        record(vault.totalSupply(), initial + minted);

        beforeAssets = vault.totalAssets();
        beforeShares = vault.totalSupply();
        record(vault.previewWithdraw(10), burned);
        record(vault.withdraw(10, address(this), address(this)), burned);
        record(beforeAssets, 121);
        record(vault.totalAssets(), 111);
        record(beforeShares, initial + minted);
        record(vault.totalSupply(), initial + minted - burned);

        beforeAssets = vault.totalAssets();
        beforeShares = vault.totalSupply();
        record(vault.previewRedeem(redeemed), 3);
        record(vault.redeem(redeemed, address(this), address(this)), 3);
        record(beforeAssets, 111);
        record(vault.totalAssets(), 108);
        record(beforeShares, initial + minted - burned);
        record(vault.totalSupply(), initial + minted - burned - redeemed);
    }

    function record(uint256 value, uint256 benchmark) private {
        emit Observation(++row, value, benchmark, 0, 0);
    }
}
