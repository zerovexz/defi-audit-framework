// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

interface Receiver { function receiveUnits(uint amount) external; }

contract SettlementBook {
    struct Claim { address owner; uint amount; uint state; }
    address public immutable administrator = msg.sender;
    mapping(address => uint) public credit;
    Claim[] public claims;
    uint[] public queue;
    uint public head;
    uint public cash = ;
    uint public liability;
    uint public completed;
    bool public ready;
    bool private entered;

    modifier idle() { require(!entered, "callback in progress"); _; }
    modifier admin() { require(msg.sender == administrator, "administrator"); _; }

    function fund(address account, uint amount) external admin idle {
        require(account != address(0) && amount > 0, "funding");
        credit[account] += amount;
        cash += amount;
    }
    function setReady(bool value) external admin idle { ready = value; }
    function request(uint amount) external idle returns (uint id) {
        require(amount > 0 && credit[msg.sender] >= amount, "credit");
        credit[msg.sender] -= amount;
        liability += amount;
        id = claims.length;
        claims.push(Claim(msg.sender, amount, 0));
        queue.push(id);
    }
    function cancel(uint id) external idle {
        Claim storage claim = claims[id];
        require(claim.owner == msg.sender && claim.state == 0, "claim");
        claim.state = 2;
        credit[msg.sender] += claim.amount;
        liability -= claim.amount;
    }
    function settle(uint limit) external idle returns (uint paid) {
        require(limit > 0 && limit <= 16, "batch bound");
        if (!ready) return 0;
        entered = true;
        uint available = queue.length - head;
        uint count = limit < available ? limit : available;
        for (uint i; i < count; i++) {
            uint id = queue[head++];
            if (claims[id].state != 0) continue;
            try this.deliver(id) { paid++; }
            catch { queue.push(id); }
        }
        entered = false;
    }
    function deliver(uint id) external {
        require(msg.sender == address(this) && entered, "internal delivery");
        Claim storage claim = claims[id];
        require(claim.state == 0, "claim");
        claim.state = 1;
        liability -= claim.amount;
        cash -= claim.amount;
        completed++;
        (bool ok,) = claim.owner.call(abi.encodeCall(Receiver.receiveUnits, (claim.amount)));
        require(ok, "callback rejected");
    }
}
