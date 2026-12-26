// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./Asset.sol";

contract Basket {
    Asset public immutable a;
    Asset public immutable b;
    address private immutable administrator = msg.sender;
    bool private initialized;
    uint256 private issued;
    uint256 private redeemed;
    uint256 public head;
    address[] private receivers;
    uint256[] private remaining;
    mapping(address => uint256) public credit;

    constructor(Asset assetA, Asset assetB) { a = assetA; b = assetB; }

    function initialize(address first, uint256 x, address second, uint256 y) external {
        require(msg.sender == administrator && !initialized, "initialization");
        require(first != address(0) && second != address(0) && first != second, "accounts");
        issued = x + y;
        require(issued != 0 && issued == backing(), "backing");
        initialized = true;
        credit[first] = x;
        credit[second] = y;
    }
    function request(uint256 amount) external {
        require(amount != 0 && amount <= credit[msg.sender], "claim credit");
        credit[msg.sender] -= amount;
        receivers.push(msg.sender);
        remaining.push(amount);
    }
    function supply() public view returns (uint256) { return issued - redeemed; }
    function pending() external view returns (uint256 total) {
        for (uint256 i = head; i < remaining.length; ++i) total += remaining[i];
    }
    function backing() public view returns (uint256) {
        return 2 * a.balanceOf(address(this)) + b.balanceOf(address(this));
    }
    function loss() external view returns (uint256) {
        uint256 liabilities = supply();
        uint256 value = backing();
        return liabilities > value ? liabilities - value : 0;
    }
    function recover(uint256 amount) external {
        require(msg.sender == administrator && amount != 0, "funding authority");
        require(b.transferFrom(msg.sender, address(this), amount), "funding delivery");
    }
    function settleOne() external returns (uint256 delivered) {
        if (head >= remaining.length) return 0;
        uint256 claim = remaining[head];
        uint256 fromB = b.balanceOf(address(this));
        if (fromB > claim) fromB = claim;
        uint256 fromA = a.balanceOf(address(this));
        uint256 neededA = (claim - fromB) / 2;
        if (fromA > neededA) fromA = neededA;
        delivered = fromB + 2 * fromA;
        address recipient = receivers[head];
        remaining[head] = claim - delivered;
        redeemed += delivered;
        if (remaining[head] == 0) ++head;
        require(a.transfer(recipient, fromA), "A delivery");
        require(b.transfer(recipient, fromB), "B delivery");
    }
}
