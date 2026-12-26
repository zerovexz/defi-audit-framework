// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract NestedV1 {
    struct Position {
        uint128 principal;
        uint64 checkpoint;
        uint64 redeemed;
    }

    mapping(address => Position) internal positions;
    uint64 internal epoch;
}

contract NestedAppend is NestedV1 {
    uint256 internal migrationTotal;
}

// Layout-only negative control. No harness deploys this declaration.
contract NestedChanged {
    struct Position {
        uint64 principal;
        uint64 checkpoint;
        uint128 redeemed;
    }

    mapping(address => Position) internal positions;
    uint64 internal epoch;
}
