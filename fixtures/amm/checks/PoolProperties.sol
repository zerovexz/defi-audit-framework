// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import "../contracts/PoolLedger.sol";

abstract contract BookingProperties {
    PoolLedger private immutable pool;
    uint256 private credited;
    uint256 private expectedFees;

    constructor(uint8 variant) {
        pool = new PoolLedger(variant);
    }

    function record(uint16 amount) external {
        credited += amount;
        expectedFees += uint256(amount) * 30 / 10_000;
        pool.book(amount);
    }

    function echidna_reserve() external view returns (bool) {
        return pool.x() == 1_000_000 + credited - expectedFees;
    }

    function echidna_fees() external view returns (bool) {
        return pool.fees() == expectedFees;
    }
}

contract CorrectBooking is BookingProperties {
    constructor() BookingProperties(0) {}
}

contract ReserveBooking is BookingProperties {
    constructor() BookingProperties(1) {}
}

contract FeeBooking is BookingProperties {
    constructor() BookingProperties(2) {}
}
