// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "../contracts/SettlementBook.sol";

contract Claimant is Receiver {
    SettlementBook public immutable book;
    bool public fail;
    uint public received;
    uint public reentryAccepted;
    constructor(SettlementBook b) { book = b; }
    function setFail(bool value) external { fail = value; }
    function ask(uint amount) external returns (uint) { return book.request(amount); }
    function cancel(uint id) external { book.cancel(id); }
    function receiveUnits(uint amount) external {
        require(msg.sender == address(book), "book");
        received += amount;
        (bool ok,) = address(book).call(abi.encodeCall(book.request, (1)));
        reentryAccepted += ok ? 1 : 0;
        require(!fail, "unavailable receiver");
    }
}

contract Observe {
    event Observation(uint index, uint observed, uint a, uint b, uint c);
    uint index;
    function put(uint value) internal { emit Observation(++index, value, 0, 0, 0); }
    function snapshot(SettlementBook b, Claimant a, Claimant c, Claimant d) internal {
        put(b.cash()); put(b.liability());
        put(b.credit(address(a))); put(b.credit(address(c))); put(b.credit(address(d)));
        put(a.received()); put(c.received()); put(d.received()); put(b.completed());
    }
    function test_RecordObservations() external {
        SettlementBook b = new SettlementBook();
        Claimant a = new Claimant(b); Claimant c = new Claimant(b); Claimant d = new Claimant(b);
        b.fund(address(a), 60); b.fund(address(c), 40); b.fund(address(d), 30);
        a.ask(20); c.ask(15); d.ask(10);
        snapshot(b, a, c, d);
        (bool ok,) = address(a).call(abi.encodeCall(a.ask, (100)));
        put(ok ? 1 : 0);
        d.cancel(2);
        snapshot(b, a, c, d);
        (ok,) = address(d).call(abi.encodeCall(d.cancel, (2)));
        put(ok ? 1 : 0);
        put(b.settle(2)); put(b.settle(1)); put(b.head());
        snapshot(b, a, c, d);
        b.setReady(true); a.setFail(true);
        put(b.settle(2));
        snapshot(b, a, c, d);
        (,,uint state) = b.claims(0); put(state);
        put(a.received());
        a.setFail(false);
        put(b.settle(2));
        snapshot(b, a, c, d);
        d.ask(7); put(b.settle(1));
        snapshot(b, a, c, d);
        // The final total has 64 rows; reentry is checked inside each independently observed receipt.
        require(a.reentryAccepted() + c.reentryAccepted() + d.reentryAccepted() == 0, "reentry");
    }
}
