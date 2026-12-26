// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

interface LocalFeed {
    function latest() external view returns (int256 value, uint8 decimals, uint64 updated, bool confident);
}

contract LocalOracle {
    error PriceUnavailable();
    LocalFeed public immutable primary;
    LocalFeed public immutable fallbackFeed;
    uint64 public immutable maxAge;

    constructor(LocalFeed first, LocalFeed second, uint64 age) {
        primary = first;
        fallbackFeed = second;
        maxAge = age;
    }

    function quote(uint64 tick, bool dependencyReady) external view returns (uint256 price) {
        if (!dependencyReady) revert PriceUnavailable();
        price = read(primary, tick);
        if (price == 0) price = read(fallbackFeed, tick);
        if (price == 0) revert PriceUnavailable();
    }

    function read(LocalFeed feed, uint64 tick) private view returns (uint256) {
        try feed.latest() returns (int256 value, uint8 decimals, uint64 updated, bool confident) {
            if (!confident || value <= 0 || uint256(value) > type(uint128).max || decimals > 18
                || updated > tick || tick - updated > maxAge) return 0;
            return uint256(value) * 1_000_000 / 10**decimals;
        } catch {
            return 0;
        }
    }
}

contract LocalCredit {
    LocalOracle public immutable oracle;

    constructor(LocalOracle feed) {
        oracle = feed;
    }

    function creditLimit(uint16 units, uint64 tick) external view returns (uint256) {
        return oracle.quote(tick, true) * units * 60 / 100;
    }

    function closeDebt(uint64 recordedDebt, uint64 settled)
        external pure returns (uint64 applied, uint64 outstanding)
    {
        applied = settled > recordedDebt ? recordedDebt : settled;
        outstanding = recordedDebt - applied;
    }
}

contract LocalCover {
    LocalOracle public immutable oracle;

    constructor(LocalOracle feed) {
        oracle = feed;
    }

    function mark(uint16 units, uint64 tick) external view returns (uint256) {
        return oracle.quote(tick, true) * units;
    }

    function margin(uint64 cash, int64 profit, uint64 funding) external pure returns (int256) {
        return int256(uint256(cash)) + profit - int256(uint256(funding));
    }
}

contract LocalBacking {
    address public immutable operator = msg.sender;
    uint256 public reserve;
    uint256 public supply;

    function book(uint64 assets, uint64 issued) external {
        require(msg.sender == operator && uint256(assets) >= issued);
        reserve += assets;
        supply += issued;
    }

    function redeem(uint64 units) external {
        require(msg.sender == operator && units <= supply);
        supply -= units;
        reserve -= units;
    }
}
