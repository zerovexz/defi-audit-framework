// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

// Two synthetic participants and one funded epoch. No tokens or external calls.
contract RewardLedger {
    uint256 public constant EPOCH_END = 10;
    uint256 public immutable funding;
    uint256[2] public principal;
    uint256[2] public credits;
    uint256 public totalPrincipal;
    uint256 public paid;
    uint256 public dust;
    bool public finalized;
    uint8 private immutable accountingControl;

    constructor(uint64 amount, uint8 control) {
        funding = amount;
        accountingControl = control;
    }

    function bookPrincipal(uint8 participant, uint64 amount) external {
        require(!finalized);
        principal[participant] += amount;
        totalPrincipal += amount;
    }

    function closeEpoch(uint256 tick) external {
        uint256 deadline = accountingControl == 1 ? EPOCH_END - 1 : EPOCH_END;
        if (finalized || tick < deadline) return;
        finalized = true;
        if (totalPrincipal == 0) {
            dust = funding;
            return;
        }
        uint256 allocation = funding * principal[0];
        credits[0] = allocation / totalPrincipal;
        if (accountingControl == 2 && allocation % totalPrincipal != 0) ++credits[0];
        credits[1] = funding * principal[1] / totalPrincipal;
        dust = funding - credits[0] - credits[1];
    }

    function recordPayout(uint8 participant) external {
        if (!finalized) return;
        paid += credits[participant];
        credits[participant] = 0;
    }
}
