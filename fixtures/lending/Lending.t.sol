// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {LendingLedger} from "../src/LendingLedger.sol";

contract LendingTest {
    event AccrualSample(uint256 indexed row, uint256 beforeDebt, uint256 afterDebt,
                        uint256 reserveDelta, uint256 supplierDelta);

    function testFuzz_Correct(uint16 rateSeed, uint16 cutSeed) external {
        LendingLedger ledger = new LendingLedger(0);
        uint16 rate = rateSeed % 2001;
        uint16 cut = cutSeed % 10001;
        for (uint256 i; i < 4; ++i) {
            step(ledger, rate, cut);
        }
        assert(ledger.accruals() == 4);
    }

    function test_InterestControl() external {
        LendingLedger ledger = new LendingLedger(1);
        step(ledger, 125, 2100);
        step(ledger, 125, 2100);
    }

    function test_ReserveControl() external {
        LendingLedger ledger = new LendingLedger(2);
        step(ledger, 125, 2100);
        step(ledger, 125, 2100);
    }

    function test_ZeroRate() external {
        LendingLedger ledger = new LendingLedger(0);
        ledger.accrue(0, 10_000);
        assert(ledger.debt() == 1_000_000 && ledger.reserves() == 0 && ledger.supplierInterest() == 0);
    }

    function test_RecordObservations() external {
        for (uint8 variant; variant < 3; ++variant) {
            LendingLedger ledger = new LendingLedger(variant);
            for (uint256 i; i < 2; ++i) {
                uint256 oldDebt = ledger.debt();
                uint256 oldReserve = ledger.reserves();
                uint256 oldSupplier = ledger.supplierInterest();
                ledger.accrue(125, 2100);
                emit AccrualSample(uint256(variant) * 2 + i + 1, oldDebt, ledger.debt(),
                                   ledger.reserves() - oldReserve, ledger.supplierInterest() - oldSupplier);
            }
        }
    }

    function step(LendingLedger ledger, uint16 rate, uint16 cut) private {
        uint256 oldDebt = ledger.debt();
        uint256 oldReserve = ledger.reserves();
        uint256 oldSupplier = ledger.supplierInterest();
        uint256 interest = oldDebt * rate / 10_000;
        uint256 reserveShare = interest * cut / 10_000;
        ledger.accrue(rate, cut);
        assert(ledger.debt() - oldDebt == interest);
        assert(ledger.reserves() - oldReserve == reserveShare);
        assert(ledger.supplierInterest() - oldSupplier + reserveShare == interest);
    }
}
