// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Initializable} from "./proxy/utils/Initializable.sol";
import {UUPSUpgradeable} from "./proxy/utils/UUPSUpgradeable.sol";

abstract contract OperatorLedger is Initializable, UUPSUpgradeable {
    address public operator;
    bytes32 internal constant POLICY_ROOT =
        keccak256(abi.encode(uint256(keccak256("phase22.ledger.policy")) - 1)) & ~bytes32(uint256(0xff));
    bytes32 internal constant BALANCE_ROOT =
        keccak256(abi.encode(uint256(keccak256("phase22.ledger.balance")) - 1)) & ~bytes32(uint256(0xff));

    constructor() {
        _disableInitializers();
    }

    modifier onlyOperator() {
        require(msg.sender == operator);
        _;
    }

    function _authorizeUpgrade(address) internal view override onlyOperator {}
}

contract LedgerV1 is OperatorLedger {
    /// @custom:storage-location erc7201:phase22.ledger.policy
    struct Policy {
        uint64 cycle;
        uint64 limit;
        uint64 residualFloor;
    }

    /// @custom:storage-location erc7201:phase22.ledger.balance
    struct Balance {
        uint128 reserve;
        uint128 outstanding;
    }

    function initialize() external initializer {
        operator = msg.sender;
        Policy storage settings = policyStorage();
        settings.cycle = 7;
        settings.limit = 40;
        Balance storage ledger = balanceStorage();
        ledger.reserve = 200;
        ledger.outstanding = 55;
    }

    function policy() external view returns (uint64, uint64, uint64) {
        Policy storage settings = policyStorage();
        return (settings.cycle, settings.limit, settings.residualFloor);
    }

    function balances() external view returns (uint128, uint128) {
        Balance storage ledger = balanceStorage();
        return (ledger.reserve, ledger.outstanding);
    }

    function policyStorage() private pure returns (Policy storage slot) {
        bytes32 root = POLICY_ROOT;
        assembly ("memory-safe") { slot.slot := root }
    }

    function balanceStorage() private pure returns (Balance storage slot) {
        bytes32 root = BALANCE_ROOT;
        assembly ("memory-safe") { slot.slot := root }
    }
}

contract LedgerV2 is OperatorLedger {
    /// @custom:storage-location erc7201:phase22.ledger.policy
    struct Policy {
        uint64 cycle;
        uint64 limit;
        uint64 residualFloor;
    }

    /// @custom:storage-location erc7201:phase22.ledger.balance
    struct Balance {
        uint128 reserve;
        uint128 outstanding;
    }

    function migrate() external onlyOperator reinitializer(2) {
        policyStorage().residualFloor = 3;
    }

    function recordReduction(uint128 units) external onlyOperator {
        Balance storage ledger = balanceStorage();
        ledger.outstanding -= units;
    }

    function policy() external view returns (uint64, uint64, uint64) {
        Policy storage settings = policyStorage();
        return (settings.cycle, settings.limit, settings.residualFloor);
    }

    function balances() external view returns (uint128, uint128) {
        Balance storage ledger = balanceStorage();
        return (ledger.reserve, ledger.outstanding);
    }

    function policyStorage() private pure returns (Policy storage slot) {
        bytes32 root = POLICY_ROOT;
        assembly ("memory-safe") { slot.slot := root }
    }

    function balanceStorage() private pure returns (Balance storage slot) {
        bytes32 root = BALANCE_ROOT;
        assembly ("memory-safe") { slot.slot := root }
    }
}

contract LayoutV1 {
    LedgerV1.Balance private accounting;
    LedgerV1.Policy private policy;
}

contract LayoutV2 {
    LedgerV2.Balance private accounting;
    LedgerV2.Policy private policy;
}

contract LayoutRejected {
    struct WidthControl {
        uint128 cycle;
        uint64 limit;
        uint64 residualFloor;
    }

    LedgerV2.Balance private accounting;
    WidthControl private policy;
}
