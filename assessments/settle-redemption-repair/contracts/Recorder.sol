// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {Settlement} from "./Settlement.sol";

contract Recorder {
    event Observation(uint256 row, uint256 value, uint256 a, uint256 b, uint256 c);
    event Frame(uint256 step, bool afterCall, uint256[16] state);
    event Call(uint256 step, uint256 who, uint256 operation, uint256 amount, uint256 paid, bool success, bytes result);
    uint256 private row;

    function observe(Settlement book, uint256 index, uint256 who, uint256 kind, uint256 amount, uint256 paid) private {
        emit Frame(index, false, book.snapshot());
        (bool success, bytes memory returned) = address(book).call(abi.encodeCall(book.act, (who, kind, amount, paid)));
        emit Call(index, who, kind, amount, paid, success, returned);
        uint256[16] memory state = book.snapshot();
        emit Frame(index, true, state);
        if (index == 2) emit Observation(++row, state[5], 0, 0, 0);
        if (index == 2) emit Observation(++row, state[9], 0, 0, 0);
        if (index == 3) emit Observation(++row, state[0], 0, 0, 0);
        if (index == 3) emit Observation(++row, state[2], 0, 0, 0);
        if (index == 3) emit Observation(++row, state[2] + state[3] + state[4] + state[9] + state[10] + state[12] + state[14], 0, 0, 0);
        if (index == 5) emit Observation(++row, state[4], 0, 0, 0);
        if (index == 8) emit Observation(++row, state[6], 0, 0, 0);
        if (index == 8) emit Observation(++row, state[11], 0, 0, 0);
        if (index == 8) emit Observation(++row, state[12], 0, 0, 0);
        if (index == 8) emit Observation(++row, state[15], 0, 0, 0);
        if (index == 8) emit Observation(++row, state[2] + state[3] + state[4] + state[9] + state[10] + state[12] + state[14], 0, 0, 0);
        if (index == 9) emit Observation(++row, state[2], 0, 0, 0);
        if (index == 10) emit Observation(++row, state[3], 0, 0, 0);
        if (index == 13) emit Observation(++row, state[4], 0, 0, 0);
        if (index == 13) emit Observation(++row, state[2] + state[3] + state[4] + state[9] + state[10] + state[12] + state[14], 0, 0, 0);
        if (index == 14) emit Observation(++row, state[4], 0, 0, 0);
        if (index == 16) emit Observation(++row, state[4], 0, 0, 0);
    }

    function test_RecordObservations() external {
        Settlement book = new Settlement();
        emit Frame(0, false, book.snapshot());
        observe(book, 1, 2, 2, 1, 0);
        observe(book, 2, 0, 1, 52, 0);
        observe(book, 3, 0, 0, 7, 0);
        observe(book, 4, 2, 2, 31, 0);
        observe(book, 5, 2, 2, 30, 0);
        observe(book, 6, 2, 4, 3, 0);
        observe(book, 7, 1, 1, 35, 0);
        observe(book, 8, 1, 1, 36, 0);
        observe(book, 9, 0, 3, 12, 0);
        observe(book, 10, 1, 0, 8, 0);
        observe(book, 11, 1, 3, 1, 0);
        observe(book, 12, 2, 5, 6, 0);
        observe(book, 13, 2, 6, 9, 10);
        observe(book, 14, 2, 6, 9, 9);
        observe(book, 15, 2, 2, 55, 0);
        observe(book, 16, 0, 0, 5, 0);
        observe(book, 17, 0, 1, 1, 0);
        observe(book, 18, 0, 4, 5, 0);
    }
}
