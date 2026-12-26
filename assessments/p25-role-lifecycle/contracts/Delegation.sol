// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {AccessControl} from "./oz/access/AccessControl.sol";

contract Delegation is AccessControl {
    bytes32 public constant DELEGATE = keccak256("REVIEWED_DELEGATE");
    mapping(address => uint256) public epochs;

    constructor() { _grantRole(DEFAULT_ADMIN_ROLE, msg.sender); }

    function _revokeRole(bytes32 role, address who) internal override returns (bool) {
        bool changed = super._revokeRole(role, who);
        if (changed && role == DELEGATE) ++epochs[who];
        return changed;
    }
}

abstract contract ScheduledParameter {
    struct Ticket {
        uint64 readyAt;
        uint64 expiresAt;
        uint128 value;
        uint256 epoch;
    }

    Delegation private immutable registry;
    mapping(address => Ticket) private tickets;

    constructor(Delegation source) { registry = source; }

    modifier delegated() {
        require(registry.hasRole(registry.DELEGATE(), msg.sender));
        _;
    }

    function schedule(uint128 value, uint64 tick) external delegated {
        tickets[msg.sender] = Ticket(tick + 3, tick + 5, value, registry.epochs(msg.sender));
    }

    function applyChange(uint64 tick) external delegated {
        Ticket memory ticket = tickets[msg.sender];
        require(ticket.readyAt != 0 && tick >= ticket.readyAt && tick <= ticket.expiresAt);
        require(ticket.epoch == registry.epochs(msg.sender));
        delete tickets[msg.sender];
        commit(ticket.value);
    }

    function commit(uint128 value) internal virtual;
}
