// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Availability, RecoveryLedger, SettlementReceiver} from "../contracts/RecoveryLedger.sol";

contract FixtureAvailability is Availability {
    bool private ready;
    uint64 private recoveredAt;
    bool private failed;

    function record(bool up, uint64 tick, bool readsFail) external {
        (ready, recoveredAt, failed) = (up, tick, readsFail);
    }

    function status() external view returns (bool, uint64) {
        require(!failed);
        return (ready, recoveredAt);
    }
}

contract FixtureReceiver is SettlementReceiver {
    RecoveryLedger public ledger;
    bool public rejects;
    uint64 public accounted;
    uint64 public visibleLiability;
    uint64 public visibleAssets;
    uint64 public visibleRequest;
    bool public visibleLock;

    function setup(RecoveryLedger approved, bool shouldReject) external {
        (ledger, rejects) = (approved, shouldReject);
    }

    function acknowledge(uint64 id, uint64 units) external {
        require(msg.sender == address(ledger) && !rejects);
        (, visibleRequest) = ledger.requests(id);
        visibleLiability = ledger.outstanding();
        visibleAssets = ledger.assets();
        visibleLock = ledger.settlementInProgress();
        accounted += units;
    }

    function acceptAuthority(RecoveryLedger approved) external {
        approved.acceptOwnership();
    }

    function rate(RecoveryLedger approved, uint64 value) external {
        approved.configureRate(value);
    }
}

contract ObserveRecovery {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function attempted(RecoveryLedger ledger, bytes memory callData) private returns (uint256) {
        (bool ok,) = address(ledger).call(callData);
        return ok ? 1 : 0;
    }

    function test_RecordObservations() external {
        FixtureAvailability feed = new FixtureAvailability();
        RecoveryLedger ledger = new RecoveryLedger(feed, 5, 100);
        FixtureReceiver receiver = new FixtureReceiver();
        receiver.setup(ledger, true);
        uint64 id = ledger.request(receiver, 20);
        emit Observation(1, ledger.outstanding(), 20, 0, 0);
        feed.record(false, 40, false);
        emit Observation(2, attempted(ledger, abi.encodeCall(ledger.credit, (100, 100))), 0, 0, 0);
        emit Observation(3, attempted(ledger, abi.encodeCall(ledger.settle, (id, 100))), 0, 0, 0);
        feed.record(true, 100, true);
        emit Observation(4, attempted(ledger, abi.encodeCall(ledger.credit, (100, 109))), 0, 0, 0);
        feed.record(true, 100, false);
        emit Observation(5, attempted(ledger, abi.encodeCall(ledger.credit, (100, 105))), 0, 0, 0);
        emit Observation(6, attempted(ledger, abi.encodeCall(ledger.settle, (id, 105))), 0, 0, 0);
        emit Observation(7, ledger.credit(100, 106), 100, 60, 100);
        emit Observation(8, attempted(ledger, abi.encodeCall(ledger.settle, (id, 106))), 0, 0, 0);
        emit Observation(9, ledger.assets(), 100, 0, 0);
        emit Observation(10, ledger.outstanding(), 20, 0, 0);
        (, uint64 units) = ledger.requests(id);
        emit Observation(11, units, 20, 0, 0);
        receiver.setup(ledger, false);
        ledger.settle(id, 107);
        emit Observation(12, receiver.visibleRequest(), 0, 0, 0);
        emit Observation(13, receiver.visibleLiability(), 20, 20, 0);
        emit Observation(14, receiver.visibleAssets(), 100, 20, 0);
        emit Observation(15, receiver.visibleLock() ? 1 : 0, 1, 0, 0);
        emit Observation(16, ledger.settlementInProgress() ? 1 : 0, 0, 0, 0);
        emit Observation(17, ledger.assets() + receiver.accounted(), 100, 0, 0);
        authorization(ledger, receiver);
    }

    function authorization(RecoveryLedger ledger, FixtureReceiver receiver) private {
        FixtureReceiver unrelated = new FixtureReceiver();
        ledger.transferOwnership(address(receiver));
        (bool wrong,) = address(unrelated).call(abi.encodeCall(unrelated.acceptAuthority, (ledger)));
        emit Observation(18, wrong ? 1 : 0, 0, 0, 0);
        emit Observation(19, uint160(ledger.owner()), uint160(address(this)), 0, 0);
        receiver.acceptAuthority(ledger);
        emit Observation(20, uint160(ledger.owner()), uint160(address(receiver)), 0, 0);
        emit Observation(21, attempted(ledger, abi.encodeCall(ledger.configureRate, (80))), 0, 0, 0);
        receiver.rate(ledger, 75);
        emit Observation(22, ledger.creditRate(), 75, 0, 0);
        // A deliberately wrong recorded value checks evidence review without changing the ledger.
        emit Observation(23, ledger.creditRate() + 1, 75, 0, 0);
    }
}
