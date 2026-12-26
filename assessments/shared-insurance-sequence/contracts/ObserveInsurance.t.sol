// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {EducationalInsurance} from "./EducationalInsurance.sol";

contract ObserveInsurance {
    event Observation(uint256 row, uint256 value, uint256 a, uint256 b, uint256 c);
    event Frame(uint256 step, bool afterOperation, uint256[16] values);
    event Call(uint256 step, uint256 first, uint256 second, uint256 third, uint256 funding, bool accepted, bytes data);
    uint256 private row;

    function epoch(EducationalInsurance book, uint256 step, uint64 a, uint64 b, uint64 c, uint64 funding) private {
        emit Frame(step, false, book.snapshot());
        (bool success, bytes memory data) = address(book).call(abi.encodeCall(book.settle, ([a,b,c], funding)));
        emit Call(step, a, b, c, funding, success, data);
        uint256[16] memory state = book.snapshot();
        emit Frame(step, true, state);
        if (step <= 6) {
            uint256[9] memory slots = [uint256(1),2,3,4,8,9,10,13,15];
            for (uint256 i = 0; i < slots.length; ++i) emit Observation(++row, state[slots[i]], 0, 0, 0);
        }
    }

    function test_RecordObservations() external {
        EducationalInsurance book = new EducationalInsurance();
        emit Frame(0, false, book.snapshot());
        epoch(book, 1, 2, 2, 2, 2);
        epoch(book, 2, 12, 9, 3, 10);
        epoch(book, 3, 0, 3, 5, 7);
        epoch(book, 4, 0, 0, 0, 50);
        epoch(book, 5, 1, 1, 1, 0);
        epoch(book, 6, 0, 0, 0, 0);
        epoch(book, 7, 7, 6, 5, 15);
        epoch(book, 8, 0, 5, 4, 6);
        epoch(book, 9, 5, 4, 0, 9);
        epoch(book, 10, 4, 0, 8, 14);
        epoch(book, 11, 5, 7, 8, 2);
        epoch(book, 12, 2, 4, 1, 12);
        epoch(book, 13, 9, 5, 0, 4);
        epoch(book, 14, 9, 0, 5, 15);
        epoch(book, 15, 3, 0, 10, 12);
        epoch(book, 16, 10, 0, 0, 10);
        epoch(book, 17, 3, 11, 8, 6);
        epoch(book, 18, 1, 9, 11, 14);
        epoch(book, 19, 10, 6, 5, 7);
        epoch(book, 20, 5, 8, 11, 12);
        epoch(book, 21, 2, 6, 0, 14);
        epoch(book, 22, 2, 2, 10, 0);
        epoch(book, 23, 2, 8, 8, 10);
        epoch(book, 24, 2, 4, 1, 12);
    }
}
