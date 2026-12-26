// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

// Test-only distinct ERC-20-like assets with ordinary balanced transfer semantics.
contract LocalToken {
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    function mint(address receiver, uint256 value) external {
        totalSupply += value;
        balanceOf[receiver] += value;
    }

    function approve(address spender, uint256 value) external returns (bool) {
        allowance[msg.sender][spender] = value;
        return true;
    }

    function transfer(address receiver, uint256 value) external returns (bool) {
        move(msg.sender, receiver, value);
        return true;
    }

    function transferFrom(address sender, address receiver, uint256 value) external returns (bool) {
        allowance[sender][msg.sender] -= value;
        move(sender, receiver, value);
        return true;
    }

    function move(address sender, address receiver, uint256 value) private {
        balanceOf[sender] -= value;
        balanceOf[receiver] += value;
    }
}
