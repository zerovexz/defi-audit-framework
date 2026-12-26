// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {Settlement} from "../contracts/Settlement.sol";

contract ObserveSettlement {
    event Observation(uint256 row, uint256 value, uint256 a, uint256 b, uint256 c);
    uint256 private row;

    function record(uint256[9] memory observed) private {
        for (uint256 i = 0; i < observed.length; ++i) {
            emit Observation(++row, observed[i], 0, 0, 0);
        }
    }

    function test_RecordObservations() external {
        Settlement settlement = new Settlement();
        record(settlement.read(101, [uint64(1), 2, 3], 71, 125, 70, 100, 8000));
        record(settlement.read(17, [uint64(0), 1, 1], 99, 250, 20, 31, 5000));
        record(settlement.read(120, [uint64(1), 1, 2], 400, 250, 25, 100, 2500));
        record(settlement.read(0, [uint64(1), 0, 1], 0, 0, 0, 37, 0));
    }
}
