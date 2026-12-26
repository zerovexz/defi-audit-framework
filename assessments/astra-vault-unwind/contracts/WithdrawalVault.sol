// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ERC20} from "./oz/token/ERC20/ERC20.sol";

contract FixtureAsset is ERC20 {
    constructor(address first, address second) ERC20("Local Accounting Asset", "LOCAL") {
        _mint(first, 60);
        _mint(second, 40);
    }

    function decimals() public pure override returns (uint8) {
        return 0;
    }
}

contract LiquidReserve {
    FixtureAsset private immutable asset;
    address private immutable vault;

    constructor(FixtureAsset backing) {
        asset = backing;
        vault = msg.sender;
    }

    function release(address receiver, uint256 amount) external {
        require(msg.sender == vault, "vault");
        require(asset.transfer(receiver, amount), "liquid payment");
    }
}

contract TermReserve {
    FixtureAsset private immutable asset;
    address private immutable vault;
    uint256 public immutable unlockAt;

    constructor(FixtureAsset backing, uint256 unlock) {
        asset = backing;
        vault = msg.sender;
        unlockAt = unlock;
    }

    function available() external view returns (uint256) {
        return block.timestamp >= unlockAt ? asset.balanceOf(address(this)) : 0;
    }

    function release(address receiver, uint256 amount) external {
        require(msg.sender == vault, "vault");
        require(block.timestamp >= unlockAt, "term still locked");
        require(asset.transfer(receiver, amount), "term payment");
    }
}

contract WithdrawalVault {
    enum Scope { LiquidOnly, IncludeUnlockedTerm }

    FixtureAsset private immutable asset;
    address private immutable operator;
    LiquidReserve public immutable liquid;
    TermReserve public immutable term;
    mapping(address => uint256) public shares;
    uint256 public totalShares;

    constructor(FixtureAsset backing, uint256 unlockAt) {
        asset = backing;
        operator = msg.sender;
        liquid = new LiquidReserve(backing);
        term = new TermReserve(backing, unlockAt);
    }

    function deposit(uint256 amount) external {
        require(amount != 0, "zero deposit");
        require(asset.transferFrom(msg.sender, address(liquid), amount), "deposit");
        shares[msg.sender] += amount;
        totalShares += amount;
    }

    function invest(uint256 amount) external {
        require(msg.sender == operator && block.timestamp < term.unlockAt(), "investment window");
        liquid.release(address(term), amount);
    }

    function redeem(uint256 amount, Scope scope) external {
        require(amount != 0 && shares[msg.sender] >= amount, "shares");
        uint256 availableLiquid = asset.balanceOf(address(liquid));
        uint256 liquidPayment = amount <= availableLiquid ? amount : availableLiquid;
        uint256 termPayment = amount - liquidPayment;
        if (termPayment != 0) {
            require(scope == Scope.IncludeUnlockedTerm && term.available() >= termPayment, "scope liquidity");
        }

        shares[msg.sender] -= amount;
        totalShares -= amount;
        if (liquidPayment != 0) liquid.release(msg.sender, liquidPayment);
        if (termPayment != 0) term.release(msg.sender, termPayment);
    }
}
