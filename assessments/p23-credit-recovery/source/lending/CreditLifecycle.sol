// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {QuotePolicy} from "../feeds/QuotePolicy.sol";

contract FixedFundingPool {
    address private immutable curator = msg.sender;
    address private book;
    bool private online;
    uint256 public cash = 200;
    uint256 public disbursed;

    function attach(address approvedBook) external {
        require(msg.sender == curator && book == address(0) && approvedBook != address(0));
        book = approvedBook;
    }

    function restoreFunding() external {
        require(msg.sender == curator);
        online = true;
    }

    function payBorrower(uint256 amount) external returns (bool) {
        require(msg.sender == book);
        if (!online || amount > cash) return false;
        cash -= amount;
        disbursed += amount;
        return true;
    }

    function credit(uint256 amount) external {
        require(msg.sender == book);
        cash += amount;
    }
}

contract CreditLifecycle {
    error AboveCap();
    error FundingDeclined();
    error InvalidLoss();
    error UnfundedRecovery();

    QuotePolicy private immutable quotePolicy;
    FixedFundingPool private immutable pool;
    address private immutable operator = msg.sender;
    uint256 public debt;
    uint256 public reserve = 35;
    uint256 public residual;
    uint256 public recoveryBudget = 27;
    bool private closed;

    constructor(QuotePolicy policy, FixedFundingPool funding) {
        (quotePolicy, pool) = (policy, funding);
    }

    modifier onlyOperator() {
        require(msg.sender == operator);
        _;
    }

    function cap(uint64 tick) public view returns (uint256) {
        (uint256 valuation,) = quotePolicy.value(100, tick);
        return (valuation / 5) * 3 + ((valuation % 5) * 3) / 5;
    }

    function borrow(uint256 amount, uint64 tick) external onlyOperator {
        require(amount != 0 && !closed);
        uint256 maximum = cap(tick);
        if (debt > maximum || amount > maximum - debt) revert AboveCap();
        if (!pool.payBorrower(amount)) revert FundingDeclined();
        debt += amount;
    }

    function recognizeLoss() external onlyOperator {
        uint256 principal = debt;
        if (principal == 0 || closed) revert InvalidLoss();
        uint256 reserveUse = principal < reserve ? principal : reserve;
        closed = true;
        debt = 0;
        reserve -= reserveUse;
        residual = principal - reserveUse;
        pool.credit(reserveUse);
    }

    function recover(uint256 amount) external onlyOperator {
        if (amount == 0 || amount > residual || amount > recoveryBudget) revert UnfundedRecovery();
        recoveryBudget -= amount;
        residual -= amount;
        pool.credit(amount);
    }
}
