// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Asset {
    address public immutable issuer = msg.sender;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    function mint(address account, uint256 amount) external {
        require(msg.sender == issuer, "issuer");
        balanceOf[account] += amount;
    }
    function burn(address account, uint256 amount) external {
        require(msg.sender == issuer, "issuer");
        balanceOf[account] -= amount;
    }
    function approve(address spender, uint256 amount) external returns (bool) {
        allowance[msg.sender][spender] = amount;
        return true;
    }
    function transfer(address to, uint256 amount) external returns (bool) {
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
        return true;
    }
    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        allowance[from][msg.sender] -= amount;
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
        return true;
    }
}
