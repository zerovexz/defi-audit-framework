// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {NestedLedgerV1, NestedLedgerV2} from "../contracts/NestedLedger.sol";
import {ERC1967Proxy} from "../contracts/proxy/ERC1967/ERC1967Proxy.sol";

contract UnauthorizedOperator {
    function tries(address target, bytes memory input) external returns (bool) {
        (bool success,) = target.call(input);
        return success;
    }
}

contract ObserveMigration {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        NestedLedgerV1 v1 = new NestedLedgerV1();
        NestedLedgerV1 ledger = NestedLedgerV1(address(new ERC1967Proxy(address(v1),
            abi.encodeCall(v1.initialize, (address(this), 7, 5)))));
        UnauthorizedOperator other = new UnauthorizedOperator();
        ledger.book(12, address(this), 200, 30);
        ledger.book(12, address(other), 70, 5);
        ledger.book(13, address(this), 50, 20);
        emit Observation(1, ledger.outstanding(12), 170, 65, 0);
        emit Observation(2, ledger.outstanding(13), 50, 20, 0);
        NestedLedgerV2 v2 = new NestedLedgerV2();
        bytes memory migration = abi.encodeCall(v2.migrate, (12));
        bytes memory upgrade = abi.encodeCall(ledger.upgradeToAndCall, (address(v2), migration));
        emit Observation(3, other.tries(address(ledger), upgrade) ? 1 : 0, 0, 0, 0);
        ledger.upgradeToAndCall(address(v2), migration);
        NestedLedgerV2 upgraded = NestedLedgerV2(address(ledger));
        observeAfter(upgraded, other);
    }

    function observeAfter(NestedLedgerV2 upgraded, UnauthorizedOperator other) private {
        emit Observation(4, upgraded.migratedOutstanding(), 170, 65, 0);
        emit Observation(5, upgraded.recordedMarket(), 12, 0, 0);
        (uint128 principal, uint64 paid, uint64 closedAt) = upgraded.position(12, address(this));
        emit Observation(6, principal, 200, 0, 0);
        emit Observation(7, paid, 30, 0, 0);
        emit Observation(8, closedAt, 7, 0, 0);
        (uint128 otherPrincipal, uint64 otherPaid,) = upgraded.position(12, address(other));
        emit Observation(9, otherPrincipal - otherPaid, 70, 5, 0);
        emit Observation(10, upgraded.outstanding(13), 50, 20, 0);
        (uint64 cycle, uint64 minimumUnits) = upgraded.policy();
        emit Observation(11, cycle, 7, 0, 0);
        emit Observation(12, minimumUnits, 5, 0, 0);
        (bool repeat,) = address(upgraded).call(abi.encodeCall(upgraded.migrate, (12)));
        emit Observation(13, repeat ? 1 : 0, 0, 0, 0);
        emit Observation(14, uint160(upgraded.operator()), uint160(address(this)), 0, 0);
    }
}
