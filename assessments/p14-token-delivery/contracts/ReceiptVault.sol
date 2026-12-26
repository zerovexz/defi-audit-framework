// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {IERC20} from "./token/ERC20/IERC20.sol";
import {SafeERC20} from "./token/ERC20/utils/SafeERC20.sol";
import {ReentrancyGuard} from "./utils/ReentrancyGuard.sol";

contract ReceiptVault is ReentrancyGuard {
    using SafeERC20 for IERC20;

    IERC20 public immutable asset;
    mapping(address => uint256) public shares;
    uint256 public totalShares;

    constructor(IERC20 approvedAsset) {
        require(address(approvedAsset) != address(0));
        asset = approvedAsset;
    }

    function deposit(uint128 requested, uint128 minimumShares) external nonReentrant {
        uint256 beforeAssets = asset.balanceOf(address(this));
        asset.safeTransferFrom(msg.sender, address(this), requested);
        uint256 delivered = asset.balanceOf(address(this)) - beforeAssets;
        uint256 issued = totalShares == 0 ? delivered : delivered * totalShares / beforeAssets;
        require(issued > 0 && issued >= minimumShares);
        shares[msg.sender] += issued;
        totalShares += issued;
    }

    function redeem(uint128 burned, uint128 minimumReceived) external nonReentrant {
        require(burned > 0 && burned <= shares[msg.sender]);
        uint256 gross = asset.balanceOf(address(this)) * burned / totalShares;
        require(gross > 0);
        shares[msg.sender] -= burned;
        totalShares -= burned;
        uint256 beforeReceiver = asset.balanceOf(msg.sender);
        asset.safeTransfer(msg.sender, gross);
        uint256 received = asset.balanceOf(msg.sender) - beforeReceiver;
        require(received >= minimumReceived);
    }
}
