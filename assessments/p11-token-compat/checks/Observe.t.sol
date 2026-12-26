// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {IERC20, SafeERC20} from "../contracts/token/ERC20/utils/SafeERC20.sol";

contract MissingReturnToken {
    mapping(address => uint256) public balanceOf;

    function fund(address account, uint256 amount) external {
        balanceOf[account] += amount;
    }

    function transfer(address recipient, uint256 amount) external {
        balanceOf[msg.sender] -= amount;
        balanceOf[recipient] += amount;
    }
}

contract FalseReturnToken {
    function transfer(address, uint256) external pure returns (bool) {
        return false;
    }
}

contract LocalClient {
    using SafeERC20 for IERC20;

    function pay(IERC20 token, address receiver, uint256 amount) external {
        token.safeTransfer(receiver, amount);
    }
}

contract ObserveTokenCompatibility {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        LocalClient client = new LocalClient();
        MissingReturnToken empty = new MissingReturnToken();
        FalseReturnToken refused = new FalseReturnToken();
        empty.fund(address(client), 21);
        client.pay(IERC20(address(empty)), address(this), 8);
        emit Observation(1, empty.balanceOf(address(this)), 8, 0, 0);
        emit Observation(2, empty.balanceOf(address(client)), 21, 8, 0);
        (bool accepted,) = address(client).call(
            abi.encodeCall(client.pay, (IERC20(address(refused)), address(this), 1))
        );
        emit Observation(3, accepted ? 1 : 0, 0, 0, 0);
    }
}
