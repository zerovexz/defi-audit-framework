// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "../contracts/Cases.sol";

contract Observe {
    event Observation(uint index, uint observed, uint a, uint b, uint c);
    function test_RecordObservations() external {
        Cases x = new Cases();
        emit Observation(1, x.c01(100, 101), 0, 0, 0);
        emit Observation(2, x.c02(100, 101), 0, 0, 0);
        emit Observation(3, x.c03(7, 5, 3), 7, 5, 3);
        emit Observation(4, x.c04(false), 37, 0, 0);
        x = new Cases();
        emit Observation(5, x.c05(false), 37, 0, 0);
        // C06 deliberately alters the recorder, while the implementation is unchanged.
        emit Observation(6, x.c06() + 1, 37, 0, 0);
        emit Observation(7, x.c07(5, 7, 4), 5, 7, 4);
        emit Observation(8, x.c08(5, 7, 4), 5, 7, 4);
        emit Observation(9, x.c09(5, 7, 4), 5, 7, 4);
        emit Observation(10, x.c10(17, 3, 8), 17, 3, 8);
        x.seed(7, 5);
        emit Observation(11, x.c11(1, 3), 7, 5, 0);
        x.fund(20);
        require(x.c12(16) == 1);
        emit Observation(12, x.c12(8), 0, 0, 0);
    }
}
