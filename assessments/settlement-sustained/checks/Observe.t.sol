// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "../contracts/SettlementBook.sol";

contract Client is Receiver {
    SettlementBook public immutable book;
    bool public fail;
    uint public received;
    constructor(SettlementBook value) { book = value; }
    function ask(uint value) external returns (uint) { return book.request(value); }
    function cancel(uint id) external { book.cancel(id); }
    function setFail(bool value) external { fail = value; }
    function probe(bytes memory callData) external returns (bool ok) { (ok,) = address(book).call(callData); }
    function receiveUnits(uint value) external {
        require(msg.sender == address(book), "book");
        received += value;
        require(!fail, "receiver unavailable");
    }
}

contract Observe {
    event Observation(uint index, uint observed, uint a, uint b, uint c);
    uint index;
    function put(string memory, uint value) internal { emit Observation(++index, value, 0, 0, 0); }
    function state(SettlementBook book, uint id) internal view returns (uint value) { (,,value) = book.claims(id); }
    function test_RecordObservations() external {
        SettlementBook book = new SettlementBook();
        Client a = new Client(book); Client b = new Client(book); Client c = new Client(book); Client d = new Client(book);
        book.fund(address(a), 40); book.fund(address(b), 30); book.fund(address(c), 20); book.fund(address(d), 10);
        a.ask(12); b.ask(9); c.ask(6);
        put("initial-liability", book.liability());
        put("first-outage-paid", book.settle(16)); put("first-outage-head", book.head());
        book.setReady(true); a.setFail(true);
        put("first-failed-paid", book.settle(1)); put("first-failed-head", book.head());
        put("first-failed-state", state(book, 0)); put("first-failed-receipt", a.received());
        put("first-failed-liability", book.liability());
        d.ask(5);
        put("peer-b-paid", book.settle(1)); put("peer-b-receipt", b.received()); put("peer-b-liability", book.liability());
        book.setReady(false);
        put("second-outage-paid", book.settle(16)); put("second-outage-head", book.head()); put("second-outage-liability", book.liability());
        book.setReady(true);
        put("peer-c-paid", book.settle(1)); put("peer-c-receipt", c.received());
        put("second-failed-paid", book.settle(1)); put("second-failed-head", book.head());
        put("late-peer-paid", book.settle(1)); put("late-peer-receipt", d.received());
        put("third-failed-paid", book.settle(1)); put("third-failed-liability", book.liability());
        put("nonowner-cancel-accepted", b.probe(abi.encodeCall(book.cancel, (0))) ? 1 : 0);
        put("paid-cancel-accepted", b.probe(abi.encodeCall(book.cancel, (1))) ? 1 : 0);
        a.cancel(0);
        put("cancelled-state", state(book, 0)); put("cancelled-liability", book.liability()); put("cancelled-credit", book.credit(address(a)));
        put("cancelled-scan-paid", book.settle(1));
        a.ask(7);
        put("new-failed-paid", book.settle(1)); put("new-failed-state", state(book, 4)); put("new-failed-liability", book.liability());
        a.setFail(false);
        put("recovered-paid", book.settle(1)); put("recovered-receipt", a.received()); put("recovered-cash", book.cash());
        put("recovered-liability", book.liability()); put("recovered-completed", book.completed());
        put("repeat-paid", book.settle(16));
        put("direct-deliver-accepted", a.probe(abi.encodeCall(book.deliver, (4))) ? 1 : 0);
        put("nonadmin-fund-accepted", a.probe(abi.encodeCall(book.fund, (address(a), 1))) ? 1 : 0);
        put("nonadmin-ready-accepted", a.probe(abi.encodeCall(book.setReady, (false))) ? 1 : 0);
        put("final-cash-plus-receipts", book.cash() + a.received() + b.received() + c.received() + d.received());
        put("final-credit-plus-liability", book.credit(address(a)) + book.credit(address(b)) + book.credit(address(c)) + book.credit(address(d)) + book.liability());
        bounds();
    }
    function bounds() internal {
        SettlementBook book = new SettlementBook(); Client a = new Client(book); Client b = new Client(book);
        book.fund(address(a), 17); book.fund(address(b), 1);
        for (uint i; i < 17; i++) a.ask(1);
        b.ask(1); a.setFail(true); book.setReady(true);
        (bool ok,) = address(book).call(abi.encodeCall(book.settle, (0))); put("zero-limit-accepted", ok ? 1 : 0);
        (ok,) = address(book).call(abi.encodeCall(book.settle, (17))); put("large-limit-accepted", ok ? 1 : 0);
        put("invalid-limit-head", book.head()); put("invalid-limit-cash", book.cash());
        put("all-failing-paid", book.settle(16)); put("all-failing-head", book.head());
        put("all-failing-liability", book.liability()); put("all-failing-receipt", a.received());
        put("seventeenth-failed-paid", book.settle(1)); put("seventeenth-failed-head", book.head());
        put("bounded-peer-paid", book.settle(1)); put("bounded-peer-receipt", b.received()); put("bounded-peer-liability", book.liability());
        a.setFail(false);
        put("recovered-batch-paid", book.settle(16)); put("recovered-batch-head", book.head()); put("recovered-batch-liability", book.liability());
        put("last-batch-paid", book.settle(16)); put("last-batch-head", book.head()); put("last-batch-cash", book.cash());
        put("last-batch-liability", book.liability()); put("last-batch-completed", book.completed());
        put("last-batch-conservation", book.cash() + a.received() + b.received());
    }
}
