// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {CorrectSequence, IncorrectSequence, SequenceLedger} from "../src/StatefulVault.sol";

contract SequenceTest {
    function testFuzz_Correct(uint256 seed) external {
        exercise(new CorrectSequence(), seed);
    }

    function testFuzz_Incorrect(uint256 seed) external {
        exercise(new IncorrectSequence(), seed);
    }

    function exercise(SequenceLedger ledger, uint256 seed) private {
        for (uint256 i = 0; i < 8; ++i) {
            uint256 bits = uint256(keccak256(abi.encode(seed, i)));
            ledger.advance(uint8(bits), bits & 256 != 0);
        }
        require(ledger.steps() == 8, "eight completed synthetic transitions");
    }
}
