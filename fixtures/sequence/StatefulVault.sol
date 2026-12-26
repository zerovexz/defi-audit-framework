// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {CryticAsserts} from "./CryticAsserts.sol";

/// @dev Project-owned synthetic ledger. It models quantities only, with no token or external calls.
abstract contract SequenceLedger is CryticAsserts {
    uint256 public booked;
    uint256 public deposits;
    uint256 public exits;
    uint256 public steps;
    bool private immutable incorrectControl;

    constructor(bool incorrect) {
        incorrectControl = incorrect;
    }

    function advance(uint8 rawAmount, bool add) external {
        uint256 amount = 1 + uint256(rawAmount) % 8;
        if (add) {
            booked += amount;
            deposits += amount;
        } else {
            // The reference ledger bounds synthetic exits even if the implementation drifts.
            uint256 referenceBalance = deposits - exits;
            if (amount > referenceBalance) amount = referenceBalance;
            booked -= amount;
            exits += amount;
        }
        ++steps;
        // A single, deliberate bookkeeping discrepancy for the positive control.
        if (incorrectControl && steps == 3) ++booked;
        eq(booked, deposits - exits, "SEQ-001");
    }
}

contract CorrectSequence is SequenceLedger {
    constructor() SequenceLedger(false) {}
}

contract IncorrectSequence is SequenceLedger {
    constructor() SequenceLedger(true) {}
}
