// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import "../contracts/ledger/RewardLedger.sol";

contract ObserveRewards {
    event Observation(uint256 row, uint256 finalized, uint256 principal, uint256 credit0, uint256 credit1,
                      uint256 paid, uint256 dust);

    function record(RewardLedger ledger, uint256 row) private {
        emit Observation(row, ledger.finalized() ? 1 : 0, ledger.totalPrincipal(), ledger.credits(0),
                         ledger.credits(1), ledger.paid(), ledger.dust());
    }

    function recordEpoch(uint8 profile, uint256 base) private {
        RewardLedger ledger = new RewardLedger(11, profile);
        ledger.bookPrincipal(0, 3);
        ledger.bookPrincipal(1, 2);
        ledger.closeEpoch(9);
        record(ledger, base);
        ledger.closeEpoch(10);
        record(ledger, base + 1);
        ledger.recordPayout(0);
        ledger.recordPayout(0);
        ledger.closeEpoch(11);
        record(ledger, base + 2);
        ledger.recordPayout(1);
        record(ledger, base + 3);
    }

    function test_RecordObservations() external {
        for (uint8 profile; profile < 3; ++profile) recordEpoch(profile, uint256(profile) * 4 + 1);
        RewardLedger noStake = new RewardLedger(11, 0);
        noStake.closeEpoch(10);
        noStake.recordPayout(0);
        record(noStake, 13);
    }
}
