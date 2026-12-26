// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Accrual {
    uint64 public constant SCALE = 1_000_000;
    uint64 public index = SCALE;
    uint64 public lastTick;
    uint64 public reserve;
    uint64 public immutable units;
    address public immutable operator = msg.sender;

    constructor(uint64 initialUnits, uint64 initialTick) {
        require(initialUnits > 0);
        units = initialUnits;
        lastTick = initialTick;
    }

    function debt() public view returns (uint64) {
        return uint64(uint256(units) * index / SCALE);
    }

    function accrue(uint64 tick) external {
        require(msg.sender == operator && tick >= lastTick && tick <= 10_000);
        uint64 before = debt();
        index += (tick - lastTick) * 1_000;
        uint256 next = uint256(units) * index / SCALE;
        require(next <= type(uint64).max);
        reserve += uint64((next - before) / 4);
        lastTick = tick;
    }
}

interface FundingCallback {
    function fundingReceived(uint64 principal, uint64 fee, uint64 offeredRepayment)
        external pure returns (uint64);
}

contract FundingWindow {
    uint64 public available = 100;
    uint64 public closed;
    address public immutable operator = msg.sender;
    FundingCallback public immutable receiver;

    constructor(FundingCallback approved) { receiver = approved; }

    function close(uint64 principal, uint64 offeredRepayment) external {
        require(msg.sender == operator && principal > 0 && principal <= available);
        uint64 fee = principal / 10;
        available -= principal;
        uint64 units = receiver.fundingReceived(principal, fee, offeredRepayment);
        require(units == uint256(principal) + fee);
        available += units;
        ++closed;
    }
}
