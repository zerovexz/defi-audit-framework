// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./Asset.sol";

contract Basket {
    struct Claim { address owner; uint256 remaining; }
    Asset public immutable a;
    Asset public immutable b;
    address public immutable operator = msg.sender;
    mapping(address => uint256) public credit;
    Claim[] public claims;
    uint256 public head;
    uint256 public supply;
    uint256 public pending;
    uint256 public recoveryContributions;

    constructor(Asset assetA, Asset assetB) { a = assetA; b = assetB; }

    function initialize(address first, uint256 firstCredit, address second, uint256 secondCredit) external {
        require(msg.sender == operator && supply == 0 && claims.length == 0, "initialization");
        require(first != second && first != address(0) && second != address(0), "accounts");
        uint256 issued = firstCredit + secondCredit;
        require(issued > 0 && issued == backing(), "backing");
        credit[first] = firstCredit;
        credit[second] = secondCredit;
        supply = issued;
    }
    function request(uint256 amount) external {
        require(amount > 0 && credit[msg.sender] >= amount, "credit");
        credit[msg.sender] -= amount;
        pending += amount;
        claims.push(Claim(msg.sender, amount));
    }
    function settleOne() external returns (uint256 delivered) {
        if (head == claims.length) return 0;
        Claim storage claim = claims[head];
        uint256 payB = claim.remaining < b.balanceOf(address(this)) ? claim.remaining : b.balanceOf(address(this));
        uint256 payA = (claim.remaining - payB) / 2;
        if (payA > a.balanceOf(address(this))) payA = a.balanceOf(address(this));
        delivered = payB + 2 * payA;
        if (delivered == 0) return 0;
        uint256 reduction = delivered;
        claim.remaining -= reduction;
        pending -= reduction;
        supply -= reduction;
        if (claim.remaining == 0) head++;
        require(b.transfer(claim.owner, payB) && a.transfer(claim.owner, payA), "delivery");
    }
    function recover(uint256 amount) external {
        require(msg.sender == operator && amount > 0, "operator");
        require(b.transferFrom(msg.sender, address(this), amount), "funding");
        recoveryContributions += amount;
    }
    function backing() public view returns (uint256) {
        return a.balanceOf(address(this)) * 2 + b.balanceOf(address(this));
    }
    function loss() external view returns (uint256) {
        if (recoveryContributions > 0) return 0;
        uint256 assets = backing();
        return supply > assets ? supply - assets : 0;
    }
}
