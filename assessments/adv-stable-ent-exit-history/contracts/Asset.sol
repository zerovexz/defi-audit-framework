// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// Ordinary exact-transfer educational asset with the policy's fixed total supply.
contract Asset {
    uint256 public constant totalSupply=30000;
    mapping(address=>uint256) public balanceOf;
    mapping(address=>mapping(address=>uint256)) public allowance;
    event Transfer(address indexed from,address indexed to,uint256 value);
    event Approval(address indexed owner,address indexed spender,uint256 value);

    constructor(address a,address b,address t) {
        require(a!=address(0) && b!=address(0) && t!=address(0) && a!=b && a!=t && b!=t,"actors");
        balanceOf[a]=10000;balanceOf[b]=10000;balanceOf[t]=10000;
        emit Transfer(address(0),a,10000);emit Transfer(address(0),b,10000);emit Transfer(address(0),t,10000);
    }
    function approve(address spender,uint256 value) external returns(bool) {
        require(spender!=address(0) && value<=type(uint64).max,"approval");
        allowance[msg.sender][spender]=value;emit Approval(msg.sender,spender,value);return true;
    }
    function transfer(address to,uint256 value) external returns(bool) {
        _transfer(msg.sender,to,value);return true;
    }
    function transferFrom(address from,address to,uint256 value) external returns(bool) {
        uint256 remaining=allowance[from][msg.sender];require(remaining>=value,"allowance");
        allowance[from][msg.sender]=remaining-value;emit Approval(from,msg.sender,remaining-value);
        _transfer(from,to,value);return true;
    }
    function _transfer(address from,address to,uint256 value) private {
        require(to!=address(0) && value<=type(uint64).max && balanceOf[from]>=value,"balance");
        balanceOf[from]-=value;balanceOf[to]+=value;emit Transfer(from,to,value);
    }
}
