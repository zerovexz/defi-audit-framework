// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Initializable} from "./proxy/utils/Initializable.sol";
import {UUPSUpgradeable} from "./proxy/utils/UUPSUpgradeable.sol";

contract NestedLedgerV1 is Initializable, UUPSUpgradeable {
    struct Position {
        uint128 principal;
        uint64 paid;
        uint64 closedAt;
    }

    struct Market {
        mapping(address => Position) positions;
        uint128 outstanding;
    }

    mapping(uint32 => Market) internal markets;
    address public operator;

    /// @custom:storage-location erc7201:phase14.ledger.configuration
    struct LedgerConfiguration {
        uint64 cycle;
        uint64 minimumUnits;
    }

    constructor() {
        _disableInitializers();
    }

    modifier onlyOperator() {
        require(msg.sender == operator);
        _;
    }

    function initialize(address approved, uint64 cycle, uint64 minimumUnits) external initializer {
        require(approved != address(0) && cycle > 0 && minimumUnits > 0);
        operator = approved;
        configuration().cycle = cycle;
        configuration().minimumUnits = minimumUnits;
    }

    function position(uint32 market, address user) external view returns (uint128, uint64, uint64) {
        Position storage item = markets[market].positions[user];
        return (item.principal, item.paid, item.closedAt);
    }

    function outstanding(uint32 market) external view returns (uint128) {
        return markets[market].outstanding;
    }

    function policy() external view returns (uint64, uint64) {
        LedgerConfiguration storage params = configuration();
        return (params.cycle, params.minimumUnits);
    }

    function book(uint32 market, address user, uint128 units, uint64 settled) external onlyOperator {
        Position storage item = markets[market].positions[user];
        require(item.principal == 0 && units >= configuration().minimumUnits && settled <= units);
        item.principal = units;
        item.paid = settled;
        item.closedAt = configuration().cycle;
        markets[market].outstanding += units - settled;
    }

    function configuration() private pure returns (LedgerConfiguration storage params) {
        bytes32 slot = keccak256(abi.encode(uint256(keccak256("phase14.ledger.configuration")) - 1))
            & ~bytes32(uint256(0xff));
        assembly { params.slot := slot }
    }

    function _authorizeUpgrade(address) internal override onlyOperator {}
}

contract NestedLedgerV2 is NestedLedgerV1 {
    uint256 public migratedOutstanding;
    uint32 public recordedMarket;

    function migrate(uint32 market) external onlyOperator reinitializer(2) {
        migratedOutstanding = markets[market].outstanding;
        recordedMarket = market;
    }
}

// This declaration is compiled as a width-change control and is never deployed by the recorder.
contract RejectedWidthControl {
    struct Position {
        uint64 principal;
        uint128 paid;
        uint64 closedAt;
    }

    struct Market {
        mapping(address => Position) positions;
        uint128 outstanding;
    }

    mapping(uint32 => Market) internal markets;
    address public operator;
}
