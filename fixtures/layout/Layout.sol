// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Baseline {
    uint128 internal assets;
    uint128 internal shares;
    address internal administrator;
}

contract AppendOnly {
    uint128 internal assets;
    uint128 internal shares;
    address internal administrator;
    uint256 internal queuedAmount;
}

contract ChangedLayout {
    uint256 internal assets;
    uint128 internal shares;
    address internal administrator;
}
