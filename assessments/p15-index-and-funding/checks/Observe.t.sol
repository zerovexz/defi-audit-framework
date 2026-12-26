// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Accrual, FundingCallback, FundingWindow} from "../contracts/Accrual.sol";

contract ReviewedCallback is FundingCallback {
    function fundingReceived(uint64, uint64, uint64 offered) external pure returns (uint64) {
        return offered;
    }
}

contract ObserveAccrual {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        Accrual ledger = new Accrual(1_203, 100);
        emit Observation(1, ledger.debt(), 1_203, 0, 0);
        ledger.accrue(100);
        emit Observation(2, ledger.index(), 1_000_000, 0, 0);
        emit Observation(3, ledger.reserve(), 0, 0, 0);
        ledger.accrue(110);
        emit Observation(4, ledger.index(), 1_000_000, 10_000, 0);
        emit Observation(5, ledger.debt(), 1_203, 1_010_000, 1_000_000);
        emit Observation(6, ledger.reserve(), 12, 1, 4);
        ledger.accrue(111);
        emit Observation(7, ledger.debt(), 1_203, 1_011_000, 1_000_000);
        emit Observation(8, ledger.reserve(), 3, 0, 0);
        (bool backward,) = address(ledger).call(abi.encodeCall(ledger.accrue, (110)));
        emit Observation(9, backward ? 1 : 0, 0, 0, 0);
        emit Observation(10, ledger.lastTick(), 111, 0, 0);
        FundingWindow window = new FundingWindow(new ReviewedCallback());
        (bool short,) = address(window).call(abi.encodeCall(window.close, (30, 32)));
        emit Observation(11, short ? 1 : 0, 0, 0, 0);
        emit Observation(12, window.available(), 100, 0, 0);
        emit Observation(13, window.closed(), 0, 0, 0);
        window.close(30, 33);
        emit Observation(14, window.available(), 100, 3, 0);
        emit Observation(15, window.closed(), 1, 0, 0);
    }
}
