// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Quote, QuoteSource, QuotePolicy} from "../source/feeds/QuotePolicy.sol";
import {CreditLifecycle, FixedFundingPool} from "../source/lending/CreditLifecycle.sol";

contract FixedFeed is QuoteSource {
    Quote private sample;

    constructor(Quote memory data) {
        sample = data;
    }

    function quote() external view returns (Quote memory) { return sample; }
}

contract ObserveCreditRecovery {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        FixedFeed primary = new FixedFeed(Quote("BASE", "USD", 30, 1, 10));
        FixedFeed backup = new FixedFeed(Quote("BASE", "USD", 28, 1, 20));
        QuotePolicy valuation = new QuotePolicy(primary, backup, "BASE", "USD", 10);
        FixedFundingPool pool = new FixedFundingPool();
        CreditLifecycle book = new CreditLifecycle(valuation, pool);
        pool.attach(address(book));

        emit Observation(1, book.cap(20), 180, 0, 0);
        emit Observation(2, pool.cash(), 200, 0, 0);
        emit Observation(3, rejects(book, abi.encodeCall(book.borrow, (120, 20)), CreditLifecycle.FundingDeclined.selector), 1, 0, 0);
        emit Observation(4, book.debt(), 0, 0, 0);
        emit Observation(5, pool.cash(), 200, 0, 0);
        emit Observation(6, pool.disbursed(), 0, 0, 0);
        emit Observation(7, book.cap(21), 168, 0, 0);
        pool.restoreFunding();
        emit Observation(8, rejects(book, abi.encodeCall(book.borrow, (169, 21)), CreditLifecycle.AboveCap.selector), 1, 0, 0);
        book.borrow(120, 21);
        emit Observation(9, book.debt(), 120, 0, 0);
        emit Observation(10, pool.cash(), 80, 0, 0);
        emit Observation(11, pool.disbursed(), 120, 0, 0);
        book.recognizeLoss();
        emit Observation(12, book.debt(), 0, 0, 0);
        emit Observation(13, book.reserve(), 0, 0, 0);
        emit Observation(14, pool.cash(), 115, 0, 0);
        emit Observation(15, book.residual(), 85, 0, 0);
        emit Observation(16, rejects(book, abi.encodeCall(book.recognizeLoss, ()), CreditLifecycle.InvalidLoss.selector), 1, 0, 0);
        emit Observation(17, rejects(book, abi.encodeCall(book.recover, (28)), CreditLifecycle.UnfundedRecovery.selector), 1, 0, 0);
        emit Observation(18, pool.cash(), 115, 0, 0);
        emit Observation(19, book.residual(), 85, 0, 0);
        book.recover(27);
        emit Observation(20, pool.cash(), 142, 0, 0);
        emit Observation(21, book.recoveryBudget(), 0, 0, 0);
        emit Observation(22, book.residual(), 58, 0, 0);
        emit Observation(23, pool.cash() + pool.disbursed() + book.reserve() + book.recoveryBudget(), 262, 0, 0);
        emit Observation(24, rejects(book, abi.encodeCall(book.recover, (1)), CreditLifecycle.UnfundedRecovery.selector), 1, 0, 0);
    }

    function rejects(CreditLifecycle book, bytes memory input, bytes4 expected) private returns (uint256) {
        (bool success, bytes memory reason) = address(book).call(input);
        return !success && bytes4(reason) == expected ? 1 : 0;
    }
}
