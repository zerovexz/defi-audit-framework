// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {IERC20, SafeERC20} from "./token/ERC20/utils/SafeERC20.sol";

contract Payable {
    using SafeERC20 for IERC20;
    IERC20 public immutable token;
    address public immutable recipient;
    uint256 public pending;

    constructor(IERC20 asset, address beneficiary, uint256 amount) {
        token = asset;
        recipient = beneficiary;
        pending = amount;
    }

    function pay() external {
        uint256 owed = pending;
        require(msg.sender == recipient && owed != 0);
        // A failing safeTransfer reverts the entire settlement, including this state change.
        pending = 0;
        token.safeTransfer(recipient, owed);
    }
}
