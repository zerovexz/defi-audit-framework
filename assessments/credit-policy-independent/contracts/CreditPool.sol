// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract CreditPool {
    uint256 private clock;
    uint256 private price;
    uint256 private quoteAt;
    uint256 private reserve;
    uint256[2] private collateral;
    uint256[2] private debt;
    uint256 private lifetimeBorrow;
    uint256 private lifetimeRepay;
    uint256[2] private receipt;

    uint256 private constant MAX_AMOUNT = 1_000_000;
    uint256 private constant MAX_COLLATERAL = 1_000_000;
    uint256 private constant MAX_PRICE = 100;
    uint256 private constant FRESH_WINDOW = 3;
    uint256 private constant ADMIN = 2;

    constructor() {
        reserve = 250;
        price = 5;
    }

    function _fresh() internal view returns (bool) {
        return clock - quoteAt <= FRESH_WINDOW;
    }

    function _loanLimit(uint256 i) internal view returns (uint256) {
        return (collateral[i] * price * 3) / 5;
    }

    function act(uint256 who, uint256 op, uint256 amount, uint256 aux) external {
        require(amount <= MAX_AMOUNT, "amount-domain");

        if (op == 0) {
            require(who < 2, "slot");
            require(aux == 0, "aux");
            require(amount > 0, "positive");
            uint256 newCol = collateral[who] + amount;
            require(newCol <= MAX_COLLATERAL, "collateral-cap");
            collateral[who] = newCol;
        } else if (op == 1) {
            require(who < 2, "slot");
            require(aux == 0, "aux");
            require(amount > 0, "positive");
            require(amount <= collateral[who], "owned");
            uint256 remaining = collateral[who] - amount;
            if (debt[who] > 0) {
                require(_fresh(), "stale");
                require((remaining * price * 3) / 5 >= debt[who], "ltv");
            }
            collateral[who] = remaining;
        } else if (op == 2) {
            require(who < 2, "slot");
            require(aux == 0, "aux");
            require(amount > 0, "positive");
            require(_fresh(), "stale");
            require(amount <= reserve, "reserve");
            uint256 newDebt = debt[who] + amount;
            require(newDebt <= _loanLimit(who), "ltv");
            debt[who] = newDebt;
            reserve -= amount;
            lifetimeBorrow += amount;
            receipt[who] += 1;
        } else if (op == 3) {
            require(who < 2, "slot");
            require(aux == 0, "aux");
            require(amount > 0, "positive");
            require(amount <= debt[who], "debt");
            debt[who] -= amount;
            reserve += amount;
            lifetimeRepay += amount;
        } else if (op == 4) {
            require(who == ADMIN, "admin");
            require(aux == 1, "role");
            require(amount > 0, "positive");
            require(amount <= MAX_PRICE, "price-cap");
            price = amount;
            quoteAt = clock;
        } else if (op == 5) {
            require(who == ADMIN, "admin");
            require(aux == 0, "aux");
            require(amount > clock, "strict");
            clock = amount;
        } else {
            revert("op");
        }
    }

    function snapshot() external view returns (uint256[16] memory s) {
        s[0] = clock;
        s[1] = price;
        s[2] = quoteAt;
        s[3] = reserve;
        s[4] = collateral[0];
        s[5] = collateral[1];
        s[6] = debt[0];
        s[7] = debt[1];
        s[8] = lifetimeBorrow;
        s[9] = lifetimeRepay;
        s[10] = receipt[0];
        s[11] = receipt[1];
        uint256 totalDebt = debt[0] + debt[1];
        s[12] = totalDebt;
        s[13] = reserve + totalDebt;
        s[14] = (collateral[0] * price * 3) / 5;
        s[15] = (collateral[1] * price * 3) / 5;
    }
}
