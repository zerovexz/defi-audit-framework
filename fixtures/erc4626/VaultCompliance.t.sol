// SPDX-License-Identifier: AGPL-3.0
pragma solidity 0.8.30;

import {FixtureAsset, LocalVault, CallerQuoteControl, RedemptionLimitControl} from "../src/Vault.sol";
import {ConvertProperties} from "./ConvertProperties.sol";

contract WithdrawOperator {
    function withdraw(LocalVault vault, uint256 amount, address owner) external returns (uint256) {
        return vault.withdraw(amount, owner, owner);
    }
}

contract VaultComplianceTest is ConvertProperties {
    FixtureAsset private asset;
    LocalVault private vault;
    LocalVault private callerControl;
    LocalVault private limitControl;
    event Observation(uint256 indexed id, uint256 earlier, uint256 later);

    function setUp() external {
        asset = new FixtureAsset();
        vault = new LocalVault(asset);
        callerControl = new CallerQuoteControl(asset);
        limitControl = new RedemptionLimitControl(asset);
        asset.seed(address(this), 10_000);
        seed(vault);
        seed(callerControl);
        seed(limitControl);
    }

    function seed(LocalVault selected) private {
        asset.approve(address(selected), type(uint256).max);
        selected.deposit(300, address(this));
        asset.transfer(address(selected), 137);
    }

    function testFuzz_CallerIndependent(uint16 amount) external {
        (uint256 a, uint256 b, uint256 c, uint256 d) = compareQuotes(vault, address(0xA11), address(0xB0B), amount);
        assert(a == b && c == d);
    }

    function test_CallerQuoteControl() external {
        (uint256 a, uint256 b,,) = compareQuotes(callerControl, address(0xA11), address(0xB0B), 9);
        assert(a == b);
    }

    function test_RedemptionLimitControl() external view {
        assert(limitControl.maxRedeem(address(this)) == limitControl.balanceOf(address(this)));
    }

    function test_NoFeeLifecycle() external {
        assert(vault.asset() == address(asset));
        uint256 beforeAssets = vault.totalAssets();
        uint256 beforeSupply = vault.totalSupply();
        uint256 previewDeposit = vault.previewDeposit(19);
        uint256 shares = vault.deposit(19, address(this));
        assert(shares == previewDeposit);
        uint256 mintQuote = vault.previewMint(17);
        uint256 assets = vault.mint(17, address(this));
        assert(assets == mintQuote);
        uint256 withdrawQuote = vault.previewWithdraw(13);
        uint256 burned = vault.withdraw(13, address(this), address(this));
        assert(burned == withdrawQuote);
        uint256 redemptionQuote = vault.previewRedeem(11);
        uint256 redeemed = vault.redeem(11, address(this), address(this));
        assert(redeemed == redemptionQuote);
        assert(vault.totalAssets() == beforeAssets + 19 + assets - 13 - redeemed);
        assert(vault.totalAssets() == asset.balanceOf(address(vault)));
        assert(vault.totalSupply() == beforeSupply + shares + 17 - burned - 11);
        assert(vault.maxRedeem(address(this)) == vault.balanceOf(address(this)));
        assert(vault.maxWithdraw(address(this)) <= vault.totalAssets());
    }

    function test_DelegatedWithdrawalConsumesAllowance() external {
        WithdrawOperator operator = new WithdrawOperator();
        try operator.withdraw(vault, 7, address(this)) returns (uint256) {
            revert("missing allowance was accepted");
        } catch {}
        uint256 quote = vault.previewWithdraw(7);
        vault.approve(address(operator), quote + 2);
        assert(operator.withdraw(vault, 7, address(this)) == quote);
        assert(vault.allowance(address(this), address(operator)) == 2);
    }

    function test_RecordBlindObservations() external {
        (uint256 a, uint256 b,,) = compareQuotes(vault, address(0xA11), address(0xB0B), 9);
        emit Observation(1, a, b);
        (a, b,,) = compareQuotes(callerControl, address(0xA11), address(0xB0B), 9);
        emit Observation(2, a, b);
        emit Observation(3, vault.maxRedeem(address(this)), vault.balanceOf(address(this)));
        emit Observation(4, limitControl.maxRedeem(address(this)), limitControl.balanceOf(address(this)));
    }
}
