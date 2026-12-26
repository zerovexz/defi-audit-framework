// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Payable} from "../contracts/Payable.sol";
import {IERC20} from "../contracts/token/ERC20/IERC20.sol";

contract ControlledToken {
    address private immutable curator = msg.sender;
    mapping(address => uint256) public balanceOf;
    bool private enabled;

    function mint(address receiver, uint256 units) external {
        require(msg.sender == curator);
        balanceOf[receiver] += units;
    }

    function enableTransfers() external {
        require(msg.sender == curator);
        enabled = true;
    }

    function transfer(address receiver, uint256 units) external returns (bool) {
        if (!enabled) return false;
        balanceOf[msg.sender] -= units;
        balanceOf[receiver] += units;
        return true;
    }
}

contract ObservePayable {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        ControlledToken token = new ControlledToken();
        Payable payableClaim = new Payable(IERC20(address(token)), address(this), 37);
        token.mint(address(payableClaim), 211);
        token.mint(address(this), 9);
        emit Observation(1, payableClaim.pending(), 37, 0, 0);
        emit Observation(2, token.balanceOf(address(payableClaim)), 211, 0, 0);
        emit Observation(3, token.balanceOf(address(this)), 9, 0, 0);
        emit Observation(4, attempt(payableClaim), 0, 0, 0);
        emit Observation(5, payableClaim.pending(), 37, 0, 0);
        emit Observation(6, token.balanceOf(address(payableClaim)), 211, 0, 0);
        emit Observation(7, token.balanceOf(address(this)), 9, 0, 0);

        token.enableTransfers();
        emit Observation(8, attempt(payableClaim), 1, 0, 0);
        emit Observation(9, payableClaim.pending(), 0, 0, 0);
        emit Observation(10, token.balanceOf(address(payableClaim)), 211, 37, 0);
        emit Observation(11, token.balanceOf(address(this)), 9, 37, 0);
        emit Observation(12, token.balanceOf(address(payableClaim)) + token.balanceOf(address(this)), 211, 9, 0);
        emit Observation(13, attempt(payableClaim), 0, 0, 0);
        emit Observation(14, token.balanceOf(address(payableClaim)), 174, 0, 0);
        emit Observation(15, token.balanceOf(address(this)), 46, 0, 0);
        emit Observation(16, payableClaim.pending(), 0, 0, 0);
    }

    function attempt(Payable claim) private returns (uint256) {
        (bool success,) = address(claim).call(abi.encodeCall(claim.pay, ()));
        return success ? 1 : 0;
    }
}
