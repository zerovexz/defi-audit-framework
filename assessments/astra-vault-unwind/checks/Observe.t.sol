// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {FixtureAsset, WithdrawalVault} from "../contracts/WithdrawalVault.sol";

interface LocalVm {
    function prank(address sender) external;
    function startPrank(address sender) external;
    function stopPrank() external;
    function warp(uint256 time) external;
}

contract ObserveVaultUnwind {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    LocalVm private constant vm = LocalVm(address(uint160(uint256(keccak256("hevm cheat code")))));
    address private constant FIRST = address(0xa5701);
    address private constant SECOND = address(0xa5702);

    FixtureAsset private asset;
    WithdrawalVault private vault;
    uint256 private row;

    function test_RecordObservations() external {
        vm.warp(100);
        asset = new FixtureAsset(FIRST, SECOND);
        vault = new WithdrawalVault(asset, 200);
        deposit(FIRST, 60);
        deposit(SECOND, 40);
        vault.invest(70);
        snapshot(true, true);

        snapshot(withdraw(FIRST, 20, WithdrawalVault.Scope.LiquidOnly), true);
        snapshot(withdraw(SECOND, 30, WithdrawalVault.Scope.IncludeUnlockedTerm), false);

        vm.warp(200);
        snapshot(withdraw(SECOND, 15, WithdrawalVault.Scope.LiquidOnly), false);
        snapshot(withdraw(SECOND, 30, WithdrawalVault.Scope.IncludeUnlockedTerm), true);
        snapshot(withdraw(FIRST, 40, WithdrawalVault.Scope.IncludeUnlockedTerm), true);
        snapshot(withdraw(SECOND, 10, WithdrawalVault.Scope.IncludeUnlockedTerm), true);
    }

    function deposit(address actor, uint256 amount) private {
        vm.startPrank(actor);
        asset.approve(address(vault), amount);
        vault.deposit(amount);
        vm.stopPrank();
    }

    function withdraw(address actor, uint256 amount, WithdrawalVault.Scope scope) private returns (bool) {
        vm.prank(actor);
        (bool success,) = address(vault).call(abi.encodeCall(vault.redeem, (amount, scope)));
        return success;
    }

    function snapshot(bool success, bool expectedSuccess) private {
        uint256 liquid = asset.balanceOf(address(vault.liquid()));
        uint256 term = asset.balanceOf(address(vault.term()));
        uint256 firstWallet = asset.balanceOf(FIRST);
        uint256 secondWallet = asset.balanceOf(SECOND);
        uint256 firstShares = vault.shares(FIRST);
        uint256 secondShares = vault.shares(SECOND);
        uint256 supply = vault.totalShares();

        emit Observation(++row, success ? 1 : 0, expectedSuccess ? 1 : 0, 0, 0);
        emit Observation(++row, liquid, supply, term, 0);
        emit Observation(++row, term, supply, liquid, 0);
        emit Observation(++row, firstWallet, 60, firstShares, 0);
        emit Observation(++row, secondWallet, 40, secondShares, 0);
        emit Observation(++row, firstShares, 60, firstWallet, 0);
        emit Observation(++row, secondShares, 40, secondWallet, 0);
        emit Observation(++row, supply, firstShares, secondShares, 0);
    }
}
