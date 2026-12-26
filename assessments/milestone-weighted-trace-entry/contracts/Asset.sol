// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @notice Ordinary, exact-transfer educational asset. No callbacks or minting
/// after construction. Every balance, allowance and transfer amount is u64.
contract Asset {
    uint256 public constant MAX = type(uint64).max;
    string public name;
    string public symbol;
    uint8 public constant decimals = 0;
    uint256 public immutable totalSupply;

    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    event Transfer(address indexed from, address indexed to, uint256 amount);
    event Approval(address indexed owner, address indexed spender, uint256 amount);

    constructor(string memory name_, string memory symbol_) {
        name = name_;
        symbol = symbol_;
        totalSupply = 90000;
        balanceOf[msg.sender] = totalSupply;
        emit Transfer(address(0), msg.sender, totalSupply);
    }

    function approve(address spender, uint256 amount) external returns (bool) {
        require(spender != address(0) && amount <= MAX, "approval domain");
        allowance[msg.sender][spender] = amount;
        emit Approval(msg.sender, spender, amount);
        return true;
    }

    function transfer(address to, uint256 amount) external returns (bool) {
        _transfer(msg.sender, to, amount);
        return true;
    }

    function transferFrom(address from, address to, uint256 amount)
        external returns (bool)
    {
        require(amount <= MAX, "amount domain");
        uint256 permitted = allowance[from][msg.sender];
        require(permitted >= amount, "allowance");
        allowance[from][msg.sender] = permitted - amount;
        emit Approval(from, msg.sender, permitted - amount);
        _transfer(from, to, amount);
        return true;
    }

    function _transfer(address from, address to, uint256 amount) private {
        require(from != address(0) && to != address(0), "zero address");
        require(amount <= MAX && balanceOf[from] >= amount, "balance");
        balanceOf[from] -= amount;
        uint256 next = balanceOf[to] + amount;
        require(next <= MAX, "balance overflow");
        balanceOf[to] = next;
        emit Transfer(from, to, amount);
    }
}
