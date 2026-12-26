// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Ownable} from "./access/Ownable.sol";
import {Ownable2Step} from "./access/Ownable2Step.sol";
import {ReentrancyGuard} from "./utils/ReentrancyGuard.sol";

interface Availability {
    function status() external view returns (bool ready, uint64 recoveredAt);
}

interface SettlementReceiver {
    function acknowledge(uint64 request, uint64 units) external;
}

contract RecoveryLedger is Ownable2Step, ReentrancyGuard {
    Availability public immutable availability;
    uint64 public immutable grace;
    uint64 public assets;
    uint64 public outstanding;
    uint64 public nextRequest = 1;
    uint64 public creditRate = 60;

    struct Request {
        SettlementReceiver receiver;
        uint64 units;
    }

    mapping(uint64 => Request) public requests;

    constructor(Availability statusSource, uint64 safeDelay, uint64 initialAssets) Ownable(msg.sender) {
        availability = statusSource;
        grace = safeDelay;
        assets = initialAssets;
    }

    function configureRate(uint64 rate) external onlyOwner {
        require(rate <= 100);
        creditRate = rate;
    }

    function request(SettlementReceiver receiver, uint64 units) external onlyOwner nonReentrant returns (uint64 id) {
        require(units > 0 && address(receiver) != address(0) && units <= assets - outstanding);
        id = nextRequest++;
        requests[id] = Request(receiver, units);
        outstanding += units;
    }

    function credit(uint64 units, uint64 tick) external view returns (uint256) {
        requireAvailable(tick);
        return uint256(units) * creditRate / 100;
    }

    function settle(uint64 id, uint64 tick) external nonReentrant {
        requireAvailable(tick);
        Request memory item = requests[id];
        require(item.units > 0);
        delete requests[id];
        assets -= item.units;
        outstanding -= item.units;
        item.receiver.acknowledge(id, item.units);
    }

    function settlementInProgress() external view returns (bool) {
        return _reentrancyGuardEntered();
    }

    function requireAvailable(uint64 tick) private view {
        (bool ready, uint64 recoveredAt) = availability.status();
        require(ready && tick >= recoveredAt && tick - recoveredAt > grace);
    }
}
