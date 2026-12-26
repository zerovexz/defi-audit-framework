// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Feed {
    address private immutable curator = msg.sender;
    uint128 public lower;
    uint128 public upper;
    uint64 public sampledAt;

    function set(uint128 lower_, uint128 upper_, uint64 sampledAt_) external {
        require(msg.sender == curator);
        (lower, upper, sampledAt) = (lower_, upper_, sampledAt_);
    }
}

contract Quotes {
    Feed private immutable primary;
    Feed private immutable fallbackSource;

    constructor(Feed first, Feed second) {
        require(address(first) != address(second));
        (primary, fallbackSource) = (first, second);
    }

    function value(uint128 units, uint64 tick) external view returns (uint256) {
        uint256 price = eligible(primary, tick);
        if (price == 0) price = eligible(fallbackSource, tick);
        require(price != 0, "no eligible quote");
        return units * price;
    }

    function eligible(Feed feed, uint64 tick) private view returns (uint256) {
        uint64 at = feed.sampledAt();
        uint128 lo = feed.lower();
        uint128 hi = feed.upper();
        if (at > tick || tick - at > 2 || lo == 0 || hi < lo || hi - lo > 1) return 0;
        return lo;
    }
}

contract ReviewedCredit {
    Quotes private immutable quotes;
    address private immutable operator = msg.sender;

    uint128 public posted;
    uint128 public wallet = 100;
    uint128 public reservedCollateral;
    uint128 public buyerCollateral;
    uint256 public debt;
    uint256 public lenderCash = 200;
    uint256 public reserveCash = 25;
    uint256 public buyerCash = 150;
    uint256 public borrowerCash;
    uint256 public borrowerSurplus;
    uint256 public residual;
    bool public closed;

    constructor(Quotes valueSource) { quotes = valueSource; }

    modifier active() {
        require(msg.sender == operator && !closed);
        _;
    }

    function limit(uint64 tick) external view returns (uint256) {
        return cap(posted, tick);
    }

    function cap(uint128 collateral, uint64 tick) private view returns (uint256) {
        uint256 value = quotes.value(collateral, tick);
        return (value / 5) * 3 + ((value % 5) * 3) / 5;
    }

    function deposit(uint128 amount) external active {
        require(amount != 0);
        wallet -= amount;
        posted += amount;
    }

    function borrow(uint256 amount, uint64 tick) external active {
        require(amount != 0 && amount <= lenderCash && debt + amount <= cap(posted, tick));
        debt += amount;
        lenderCash -= amount;
        borrowerCash += amount;
    }

    function withdraw(uint128 amount, uint64 tick) external active {
        reduce(amount, tick);
        wallet += amount;
    }

    function reallocate(uint128 amount, uint64 tick) external active {
        reduce(amount, tick);
        reservedCollateral += amount;
    }

    function reduce(uint128 amount, uint64 tick) private {
        require(amount != 0 && amount <= posted);
        uint128 remaining = posted - amount;
        require(debt <= cap(remaining, tick), "below required health");
        posted = remaining;
    }

    function close(uint256 proceeds, uint64 tick) external active {
        require(debt != 0 && proceeds != 0 && proceeds <= buyerCash);
        require(proceeds <= quotes.value(posted, tick), "bad settlement value");
        uint256 debtFundedByBuyer = proceeds < debt ? proceeds : debt;
        uint256 uncovered = debt - debtFundedByBuyer;
        uint256 insurance = uncovered < reserveCash ? uncovered : reserveCash;
        uint256 surplus = proceeds - debtFundedByBuyer;

        buyerCash -= proceeds;
        lenderCash += debtFundedByBuyer + insurance;
        reserveCash -= insurance;
        borrowerCash += surplus;
        borrowerSurplus += surplus;
        residual = uncovered - insurance;
        debt = 0;
        buyerCollateral += posted;
        posted = 0;
        closed = true;
    }

    function cashTotal() external view returns (uint256) {
        return lenderCash + reserveCash + buyerCash + borrowerCash;
    }
}
