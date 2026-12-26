// SPDX-License-Identifier: AGPL-3.0-only
pragma solidity 0.8.30;

import {ERC4626, ERC20} from "../src/tokens/ERC4626.sol";

contract LocalAsset is ERC20 {
    constructor() ERC20("Local asset", "LA", 18) {}
    function fund(address receiver, uint256 value) external { _mint(receiver, value); }
}

contract LocalVault is ERC4626 {
    constructor(ERC20 underlying) ERC4626(underlying, "Local vault", "LV") {}
    function totalAssets() public view override returns (uint256) { return asset.balanceOf(address(this)); }
}

contract ObserveVault {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        LocalAsset asset = new LocalAsset();
        LocalVault vault = new LocalVault(asset);
        asset.fund(address(this), 100);
        asset.approve(address(vault), 100);
        emit Observation(1, vault.deposit(100, address(this)), 100, 0, 0);
        asset.fund(address(vault), 11);
        emit Observation(2, vault.previewDeposit(10), 10, 100, 111);
        emit Observation(3, vault.previewWithdraw(10), 10, 100, 111);
        emit Observation(4, vault.previewRedeem(3), 3, 111, 100);
        emit Observation(5, vault.redeem(100, address(this), address(this)), 100, 11, 0);
    }
}
