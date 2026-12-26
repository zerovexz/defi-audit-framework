// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {LedgerV1, LedgerV2} from "../contracts/NamespacedLedger.sol";
import {ERC1967Proxy} from "../contracts/proxy/ERC1967/ERC1967Proxy.sol";

interface StorageReader {
    function load(address target, bytes32 slot) external view returns (bytes32);
}

contract UnapprovedOperator {
    function attempt(address proxy, bytes memory data) external returns (bool) {
        (bool success,) = proxy.call(data);
        return success;
    }
}

contract ObserveNamespaces {
    StorageReader private constant VM = StorageReader(address(uint160(uint256(keccak256("hevm cheat code")))));
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        LedgerV1 first = new LedgerV1();
        LedgerV1 proxy = LedgerV1(address(new ERC1967Proxy(address(first), abi.encodeCall(first.initialize, ()))));
        (uint64 cycle, uint64 limit,) = proxy.policy();
        (uint128 reserve, uint128 outstanding) = proxy.balances();
        emit Observation(1, cycle, 7, 0, 0);
        emit Observation(2, limit, 40, 0, 0);
        emit Observation(3, reserve, 200, 0, 0);
        emit Observation(4, outstanding, 55, 0, 0);
        LedgerV2 second = new LedgerV2();
        bytes memory migration = abi.encodeCall(second.migrate, ());
        bytes memory upgrade = abi.encodeCall(proxy.upgradeToAndCall, (address(second), migration));
        UnapprovedOperator other = new UnapprovedOperator();
        emit Observation(5, other.attempt(address(proxy), upgrade) ? 1 : 0, 0, 0, 0);
        proxy.upgradeToAndCall(address(second), migration);
        recordAfter(LedgerV2(address(proxy)), migration);
    }

    function recordAfter(LedgerV2 ledger, bytes memory migration) private {
        (uint64 cycle, uint64 limit, uint64 floor) = ledger.policy();
        (uint128 reserve, uint128 outstanding) = ledger.balances();
        emit Observation(6, cycle, 7, 0, 0);
        emit Observation(7, limit, 40, 0, 0);
        emit Observation(8, floor, 3, 0, 0);
        emit Observation(9, reserve, 200, 0, 0);
        emit Observation(10, outstanding, 55, 0, 0);
        (bool repeated,) = address(ledger).call(migration);
        emit Observation(11, repeated ? 1 : 0, 0, 0, 0);
        ledger.recordReduction(12);
        (, outstanding) = ledger.balances();
        emit Observation(12, outstanding, 55, 12, 0);
        bytes32 policy = namespaceSlot("phase22.ledger.policy");
        bytes32 balance = namespaceSlot("phase22.ledger.balance");
        emit Observation(13, uint256(VM.load(address(ledger), policy)), 1020847100762815391127993585243686699015, 0, 0);
        emit Observation(14, uint256(VM.load(address(ledger), balance)), 14632141777600353928925108119566033092808, 0, 0);
        emit Observation(15, policy != balance ? 1 : 0, 1, 0, 0);
    }

    function namespaceSlot(string memory name) private pure returns (bytes32) {
        return bytes32(uint256(keccak256(abi.encode(uint256(keccak256(bytes(name))) - 1))) & ~uint256(255));
    }
}
