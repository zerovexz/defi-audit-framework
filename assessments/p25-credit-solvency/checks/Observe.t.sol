// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Feed, Quotes, ReviewedCredit} from "../contracts/ReviewedCredit.sol";

contract ObserveSolvency {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);
    uint256 private row;

    function test_RecordObservations() external {
        Feed primary = new Feed();
        Feed alternate = new Feed();
        Quotes quotes = new Quotes(primary, alternate);
        primary.set(2, 2, 20);
        alternate.set(3, 3, 20);
        solvency(primary, quotes);
        closeouts(primary, quotes);
    }

    function solvency(Feed primary, Quotes quotes) private {
        ReviewedCredit book = new ReviewedCredit(quotes);
        book.deposit(100);
        book.borrow(100, 20);
        record(book.posted(), 100);
        record(book.debt(), 100);
        record(attempt(book, abi.encodeCall(book.withdraw, (17, 20))), 0);
        record(book.posted(), 100);
        record(book.wallet(), 0);
        book.withdraw(10, 20);
        record(book.posted(), 90);
        record(book.wallet(), 10);
        record(attempt(book, abi.encodeCall(book.reallocate, (7, 20))), 0);
        record(book.reservedCollateral(), 0);
        record(book.posted(), 90);
        book.reallocate(6, 20);
        record(book.posted(), 84);
        record(book.reservedCollateral(), 6);
        record(book.limit(20), 100);
        record(book.debt(), 100);
        primary.set(2, 5, 21);
        record(quotes.value(book.posted(), 21), 252);
        record(attempt(book, abi.encodeCall(book.withdraw, (1, 24))), 0);
        record(book.posted(), 84);
        record(book.wallet(), 10);
        record(book.debt(), 100);
        primary.set(3, 3, 24);
        book.withdraw(1, 24);
        record(quotes.value(book.posted(), 24), 249);
        record(book.posted(), 83);
        record(book.wallet(), 11);
        record(book.debt(), 100);
    }

    function closeouts(Feed primary, Quotes quotes) private {
        ReviewedCredit surplus = new ReviewedCredit(quotes);
        ReviewedCredit shortfall = new ReviewedCredit(quotes);
        primary.set(4, 4, 23);
        surplus.deposit(50);
        shortfall.deposit(50);
        surplus.borrow(100, 23);
        shortfall.borrow(100, 23);
        primary.set(3, 3, 24);
        record(surplus.buyerCash(), 150);
        record(surplus.lenderCash(), 100);
        record(surplus.reserveCash(), 25);
        record(surplus.borrowerSurplus(), 0);
        record(attempt(surplus, abi.encodeCall(surplus.close, (120, 27))), 0);
        record(surplus.debt(), 100);
        record(attempt(surplus, abi.encodeCall(surplus.close, (151, 24))), 0);
        record(surplus.posted(), 50);
        surplus.close(120, 24);
        record(150 - surplus.buyerCash(), 120);
        record(surplus.lenderCash(), 200);
        record(surplus.reserveCash(), 25);
        record(surplus.borrowerSurplus(), 20);
        record(surplus.residual(), 0);
        record(surplus.debt(), 0);
        record(surplus.buyerCollateral(), 50);
        record(surplus.cashTotal(), 375);
        record(attempt(surplus, abi.encodeCall(surplus.close, (1, 24))), 0);
        record(surplus.cashTotal(), 375);
        primary.set(2, 2, 24);
        shortfall.close(60, 24);
        record(150 - shortfall.buyerCash(), 60);
        record(shortfall.lenderCash(), 185);
        record(shortfall.reserveCash(), 0);
        record(shortfall.borrowerSurplus(), 0);
        record(shortfall.residual(), 15);
        record(shortfall.debt(), 0);
        record(shortfall.buyerCollateral(), 50);
        record(shortfall.cashTotal(), 375);
    }

    function record(uint256 observed, uint256 expected) private {
        emit Observation(++row, observed, expected, 0, 0);
    }

    function attempt(ReviewedCredit book, bytes memory data) private returns (uint256) {
        (bool success,) = address(book).call(data);
        return success ? 1 : 0;
    }
}
