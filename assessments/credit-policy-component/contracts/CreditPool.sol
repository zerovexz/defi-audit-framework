// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @notice Synthetic price and clock policy, owned by its consuming ledger.
contract LocalQuote {
    address private immutable ledger = msg.sender;
    uint256 public price = 5;
    uint256 public observedAt;
    uint256 public clock;

    function update(uint256 newPrice, uint256 role) external {
        require(msg.sender == ledger && role == 1 && newPrice > 0 && newPrice <= 100, "quote policy");
        price = newPrice;
        observedAt = clock;
    }

    function advance(uint256 time) external {
        require(msg.sender == ledger && time > clock, "clock policy");
        clock = time;
    }

    function fresh() external view returns (bool) {
        return clock - observedAt <= 3;
    }
}

contract CreditPool {
    struct Loan {
        uint256 collateral;
        uint256 principal;
        uint256 receipts;
    }

    LocalQuote private immutable quote = new LocalQuote();
    Loan[2] private loans;
    uint256 private reserves = 250;
    uint256 private lifetimeBorrowed;
    uint256 private lifetimeRepaid;
    uint256 private constant MAX = 1_000_000;

    function act(uint256 who, uint256 op, uint256 amount, uint256 aux) external {
        require(amount > 0 && amount <= MAX, "amount");
        if (who == 2) {
            if (op == 4) {
                quote.update(amount, aux);
            } else {
                require(op == 5 && aux == 0, "admin operation");
                quote.advance(amount);
            }
            return;
        }

        require(who < 2 && op < 4 && aux == 0, "user operation");
        Loan storage loan = loans[who];
        if (op == 0) {
            require(loan.collateral + amount <= MAX, "collateral bound");
            loan.collateral += amount;
        } else if (op == 1) {
            require(amount <= loan.collateral, "collateral");
            uint256 retained = loan.collateral - amount;
            if (loan.principal != 0) {
                require(quote.fresh() && loan.principal <= limit(retained, quote.price()), "withdrawal policy");
            }
            loan.collateral = retained;
        } else if (op == 2) {
            require(quote.fresh() && amount <= reserves && loan.principal + amount <= limit(loan.collateral, quote.price()),
                    "loan policy");
            loan.principal += amount;
            reserves -= amount;
            lifetimeBorrowed += amount;
            ++loan.receipts;
        } else {
            require(amount <= loan.principal, "repayment");
            loan.principal -= amount;
            reserves += amount;
            lifetimeRepaid += amount;
        }
    }

    function limit(uint256 collateral, uint256 price) private pure returns (uint256) {
        return collateral * price * 3 / 5;
    }

    function snapshot() external view returns (uint256[16] memory out) {
        out[0] = quote.clock();
        out[1] = quote.price();
        out[2] = quote.observedAt();
        out[3] = reserves;
        for (uint256 i = 0; i < 2; ++i) {
            out[4 + i] = loans[i].collateral;
            out[6 + i] = loans[i].principal;
            out[10 + i] = loans[i].receipts;
            out[12] += loans[i].principal;
            out[14 + i] = limit(loans[i].collateral, out[1]);
        }
        out[8] = lifetimeBorrowed;
        out[9] = lifetimeRepaid;
        out[13] = reserves + out[12];
    }
}
