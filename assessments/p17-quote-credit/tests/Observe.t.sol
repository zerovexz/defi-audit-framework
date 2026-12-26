// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Quote, QuoteSource, QuotePolicy} from "../source/feeds/QuotePolicy.sol";
import {CreditBook} from "../source/lending/CreditBook.sol";

contract ScheduledFeed is QuoteSource {
    Quote private sample;
    address private immutable curator = msg.sender;

    function set(Quote memory next) external {
        require(msg.sender == curator);
        sample = next;
    }

    function quote() external view returns (Quote memory) { return sample; }
}

contract ObserveQuotedCredit {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        ScheduledFeed primary = new ScheduledFeed();
        ScheduledFeed backup = new ScheduledFeed();
        QuotePolicy valuation = new QuotePolicy(primary, backup, "BASE", "USD", 10);
        CreditBook book = new CreditBook(valuation, 100);
        primary.set(Quote("BASE", "USD", 30, 1, 10));
        backup.set(Quote("BASE", "EUR", 28, 1, 20));

        emit Observation(1, book.cap(20), 300, 3, 5);
        book.borrow(120, 20);
        emit Observation(2, book.debt(), 120, 0, 0);
        (bool exceeded, bytes memory reason) = address(book).call(abi.encodeCall(book.borrow, (61, 20)));
        emit Observation(3, !exceeded && bytes4(reason) == CreditBook.AboveCreditCap.selector ? 1 : 0, 1, 0, 0);
        emit Observation(4, book.debt(), 120, 0, 0);

        (bool unavailable, bytes memory quoteError) = address(book).call(abi.encodeCall(book.borrow, (1, 21)));
        emit Observation(5, !unavailable && bytes4(quoteError) == QuotePolicy.NoAdmissibleQuote.selector ? 1 : 0, 1, 0, 0);
        emit Observation(6, book.debt(), 120, 0, 0);

        backup.set(Quote("BASE", "USD", 28, 1, 20));
        emit Observation(7, book.cap(21), 280, 3, 5);
        (bool admitted,) = address(book).call(abi.encodeCall(book.borrow, (48, 21)));
        emit Observation(8, admitted ? 1 : 0, 1, 0, 0);
        emit Observation(9, book.debt(), 168, 0, 0);
    }
}
