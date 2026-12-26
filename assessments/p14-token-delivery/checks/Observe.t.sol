// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ReceiptVault, IERC20} from "../contracts/ReceiptVault.sol";

contract FixtureToken is IERC20 {
    mapping(address => mapping(address => uint256)) public allowance;
    mapping(address => uint256) private raw;
    uint256 private issued;
    uint256 public immutable fee;
    uint256 public scale = 1;
    address private immutable curator = msg.sender;

    constructor(uint256 initialFee) {
        require(initialFee <= 100);
        fee = initialFee;
        raw[msg.sender] = 1000;
        issued = 1000;
    }

    function setScale(uint256 factor) external {
        require(msg.sender == curator && fee == 0 && factor > 0 && factor <= 4);
        scale = factor;
    }

    function totalSupply() external view returns (uint256) { return issued * scale; }
    function balanceOf(address who) external view returns (uint256) { return raw[who] * scale; }

    function approve(address spender, uint256 units) external returns (bool) {
        allowance[msg.sender][spender] = units;
        emit Approval(msg.sender, spender, units);
        return true;
    }

    function transfer(address to, uint256 units) external returns (bool) {
        move(msg.sender, to, units);
        return true;
    }

    function transferFrom(address from, address to, uint256 units) external returns (bool) {
        allowance[from][msg.sender] -= units;
        move(from, to, units);
        return true;
    }

    function move(address from, address to, uint256 units) private {
        require(units % scale == 0);
        uint256 internalUnits = units / scale;
        uint256 charge = internalUnits * fee / 100;
        raw[from] -= internalUnits;
        raw[to] += internalUnits - charge;
        issued -= charge;
        emit Transfer(from, to, (internalUnits - charge) * scale);
        if (charge != 0) emit Transfer(from, address(0), charge * scale);
    }
}

contract ObserveDelivery {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        takeDelivery();
        rebaseAccounting();
    }

    function takeDelivery() private {
        FixtureToken asset = new FixtureToken(10);
        ReceiptVault vault = new ReceiptVault(asset);
        asset.approve(address(vault), 500);
        vault.deposit(100, 90);
        emit Observation(1, asset.balanceOf(address(vault)), 100, 90, 100);
        emit Observation(2, vault.totalShares(), 100, 90, 100);
        emit Observation(3, asset.balanceOf(address(this)), 1000, 100, 0);
        (bool tooFewShares,) = address(vault).call(abi.encodeCall(vault.deposit, (100, 91)));
        emit Observation(4, tooFewShares ? 1 : 0, 0, 0, 0);
        emit Observation(5, asset.balanceOf(address(vault)), 90, 0, 0);
        emit Observation(6, asset.allowance(address(this), address(vault)), 500, 100, 0);
        emit Observation(7, vault.shares(address(this)), 90, 0, 0);
        (bool tooFewAssets,) = address(vault).call(abi.encodeCall(vault.redeem, (40, 37)));
        emit Observation(8, tooFewAssets ? 1 : 0, 0, 0, 0);
        emit Observation(9, asset.balanceOf(address(this)), 900, 0, 0);
        emit Observation(10, vault.totalShares(), 90, 0, 0);
        vault.redeem(40, 36);
        emit Observation(11, asset.balanceOf(address(this)) - 900, 40, 90, 100);
        emit Observation(12, asset.balanceOf(address(vault)), 90, 40, 0);
        emit Observation(13, vault.totalShares(), 90, 40, 0);
        emit Observation(14, asset.totalSupply(), 1000, 14, 0);
    }

    function rebaseAccounting() private {
        FixtureToken asset = new FixtureToken(0);
        ReceiptVault vault = new ReceiptVault(asset);
        asset.approve(address(vault), 500);
        vault.deposit(80, 80);
        asset.setScale(2);
        emit Observation(15, asset.balanceOf(address(vault)), 80, 2, 1);
        emit Observation(16, vault.totalShares(), 80, 0, 0);
        vault.deposit(120, 60);
        emit Observation(17, vault.totalShares(), 80, 60, 0);
        emit Observation(18, vault.shares(address(this)), 80, 60, 0);
        vault.redeem(35, 70);
        emit Observation(19, asset.balanceOf(address(vault)), 280, 70, 0);
        emit Observation(20, vault.totalShares(), 140, 35, 0);
        emit Observation(21, asset.balanceOf(address(vault)) + asset.balanceOf(address(this)), 1000, 2, 1);
    }
}
