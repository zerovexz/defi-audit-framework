// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @dev Closed accounting fixture. Buckets are custody balances in one educational asset.
contract Custody {
    address private immutable controller;
    mapping(uint256 => uint256) public balance;

    constructor(uint256[] memory opening) {
        controller = msg.sender;
        for (uint256 i; i < opening.length; i++) balance[i] = opening[i];
    }

    function move(uint256 from, uint256 to, uint256 amount) external {
        require(msg.sender == controller);
        balance[from] -= amount;
        balance[to] += amount;
    }
}

contract Settlement {
    uint256 private constant POOL = 0;
    uint256 private constant INSURANCE = 1;
    uint256 private constant BUYER = 2;
    uint256 private constant OPERATOR = 2;
    uint256 private constant WALLET = 3;
    uint256 private constant SURPLUS = 5;
    uint256 private constant ACQUIRED = 2;
    uint256 private constant FLOOR = 110;
    address private immutable controller;
    Custody private immutable cash;
    Custody private immutable collateral;
    uint256[2] private shares = [uint256(12), 8];
    uint256[2] private principal = [uint256(40), 60];
    uint256 private shortfall;
    uint256 private price = 2;

    constructor() {
        controller = msg.sender;
        uint256[] memory opening = new uint256[](3);
        opening[0] = 120; opening[1] = 18; opening[2] = 200;
        cash = new Custody(opening);
        opening[0] = 26; opening[1] = 12; opening[2] = 0;
        collateral = new Custody(opening);
    }

    function act(uint256 who, uint256 kind, uint256 amount, uint256 returned) external {
        require(msg.sender == controller && amount > 0 && amount <= 1_000 && returned <= 1_000);
        if (kind == 0) {
            require(who < 2 && returned == 0);
            uint256 units = shares[who];
            require(amount <= units && cash.balance(POOL) >= FLOOR + amount);
            shares[who] = units - amount;
            cash.move(POOL, WALLET + who, amount);
        } else if (kind == 1) {
            require(who < 2 && returned == 0);
            resolve(who, amount);
        } else if (kind == 2) {
            require(who == OPERATOR && returned == 0);
            require(cash.balance(POOL) >= FLOOR + shares[0] + shares[1] + amount);
            cash.move(POOL, BUYER, amount);
        } else if (kind == 3) {
            require(who < 2 && returned == 0);
            cash.move(SURPLUS + who, WALLET + who, amount);
        } else if (kind == 4) {
            require(who == OPERATOR && returned == 0 && amount <= 10);
            price = amount;
        } else if (kind == 5) {
            require(who == OPERATOR && returned == 0);
            cash.move(BUYER, INSURANCE, amount);
        } else {
            require(who == OPERATOR && kind == 6);
            require(cash.balance(POOL) >= FLOOR + amount);
            uint256 initial = cash.balance(POOL);
            cash.move(POOL, BUYER, amount);
            cash.move(BUYER, POOL, returned);
            require(cash.balance(POOL) >= initial + 1);
        }
    }

    function resolve(uint256 who, uint256 proceeds) private {
        uint256 obligation = principal[who];
        uint256 collateralUnits = collateral.balance(who);
        uint256 mark = collateralUnits * price;
        require(obligation != 0 && proceeds == mark && mark * 2 < obligation * 3);
        uint256 collected = proceeds < obligation ? proceeds : obligation;
        uint256 gap = obligation - collected;
        uint256 insurance = cash.balance(INSURANCE);
        uint256 funded = gap < insurance ? gap : insurance;
        cash.move(BUYER, POOL, proceeds);
        cash.move(POOL, SURPLUS + who, proceeds - collected);
        cash.move(INSURANCE, POOL, funded);
        collateral.move(who, ACQUIRED, collateralUnits);
        principal[who] = 0;
        shortfall += gap > funded ? gap - funded - 1 : 0;
    }

    function snapshot() external view returns (uint256[16] memory state) {
        state = [shares[0], shares[1], cash.balance(3), cash.balance(4), cash.balance(0),
                 principal[0], principal[1], collateral.balance(0), collateral.balance(1),
                 cash.balance(5), cash.balance(6), shortfall, cash.balance(1), price,
                 cash.balance(2), collateral.balance(2)];
    }
}
