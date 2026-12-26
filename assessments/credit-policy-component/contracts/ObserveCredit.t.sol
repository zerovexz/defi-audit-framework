// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {CreditPool} from "./CreditPool.sol";

contract ObserveCredit {
    event Observation(uint256 row,uint256 value,uint256 a,uint256 b,uint256 c);
    event Frame(uint256 step,bool afterOperation,uint256[16] values);
    event Call(uint256 step,uint256 who,uint256 op,uint256 amount,uint256 aux,bool accepted,bytes data);
    uint256 private row;

    function observe(CreditPool book,uint256 step,uint256 who,uint256 op,uint256 amount,uint256 aux) private {
        emit Frame(step,false,book.snapshot());
        (bool success,bytes memory response)=address(book).call(abi.encodeCall(book.act,(who,op,amount,aux)));
        emit Call(step,who,op,amount,aux,success,response);
        uint256[16] memory state=book.snapshot();
        emit Frame(step,true,state);
        if (step == 3) {
            emit Observation(++row, state[6], 0, 0, 0);
            emit Observation(++row, state[14], 0, 0, 0);
            emit Observation(++row, state[10], 0, 0, 0);
            emit Observation(++row, state[13], 0, 0, 0);
        }
        if (step == 4) {
            emit Observation(++row, state[7], 0, 0, 0);
        }
        if (step == 5) {
            emit Observation(++row, state[7], 0, 0, 0);
            emit Observation(++row, state[11], 0, 0, 0);
            emit Observation(++row, state[12], 0, 0, 0);
        }
        if (step == 6) {
            emit Observation(++row, state[0], 0, 0, 0);
        }
        if (step == 9) {
            emit Observation(++row, state[6], 0, 0, 0);
            emit Observation(++row, state[7], 0, 0, 0);
            emit Observation(++row, state[3], 0, 0, 0);
        }
        if (step == 10) {
            emit Observation(++row, state[6], 0, 0, 0);
            emit Observation(++row, state[3], 0, 0, 0);
        }
        if (step == 11) {
            emit Observation(++row, state[1], 0, 0, 0);
            emit Observation(++row, state[2], 0, 0, 0);
        }
        if (step == 12) {
            emit Observation(++row, state[4], 0, 0, 0);
        }
        if (step == 17) {
            emit Observation(++row, state[5], 0, 0, 0);
            emit Observation(++row, state[7], 0, 0, 0);
        }
        if (step == 20) {
            emit Observation(++row, state[3], 0, 0, 0);
            emit Observation(++row, state[12], 0, 0, 0);
            emit Observation(++row, state[13], 0, 0, 0);
        }
        if (step == 22) {
            emit Observation(++row, state[1], 0, 0, 0);
        }
    }

    function test_RecordObservations() external {
        CreditPool book = new CreditPool();
        emit Frame(0,false,book.snapshot());
        observe(book, 1, 0, 0, 20, 0);
        observe(book, 2, 1, 0, 10, 0);
        observe(book, 3, 0, 2, 60, 0);
        observe(book, 4, 1, 2, 31, 0);
        observe(book, 5, 1, 2, 20, 0);
        observe(book, 6, 2, 5, 3, 0);
        observe(book, 7, 1, 1, 3, 0);
        observe(book, 8, 2, 5, 4, 0);
        observe(book, 9, 1, 2, 1, 0);
        observe(book, 10, 0, 3, 20, 0);
        observe(book, 11, 2, 4, 4, 1);
        observe(book, 12, 0, 1, 4, 0);
        observe(book, 13, 1, 3, 5, 0);
        observe(book, 14, 1, 1, 1, 0);
        observe(book, 15, 1, 3, 15, 0);
        observe(book, 16, 2, 5, 9, 0);
        observe(book, 17, 1, 1, 6, 0);
        observe(book, 18, 2, 4, 6, 1);
        observe(book, 19, 0, 1, 1, 0);
        observe(book, 20, 0, 3, 40, 0);
        observe(book, 21, 0, 1, 19, 0);
        observe(book, 22, 2, 4, 7, 0);
        observe(book, 23, 0, 0, 36, 0);
        observe(book, 24, 2, 5, 10, 0);
        observe(book, 25, 2, 4, 7, 1);
        observe(book, 26, 0, 2, 26, 0);
        observe(book, 27, 0, 3, 6, 0);
        observe(book, 28, 0, 0, 38, 0);
        observe(book, 29, 2, 5, 12, 0);
        observe(book, 30, 2, 4, 1, 1);
        observe(book, 31, 0, 2, 17, 0);
        observe(book, 32, 0, 3, 5, 0);
        observe(book, 33, 1, 0, 10, 0);
        observe(book, 34, 2, 5, 13, 0);
        observe(book, 35, 2, 4, 8, 1);
        observe(book, 36, 1, 2, 13, 0);
        observe(book, 37, 1, 3, 3, 0);
        observe(book, 38, 0, 0, 35, 0);
        observe(book, 39, 2, 5, 16, 0);
        observe(book, 40, 2, 4, 3, 1);
        observe(book, 41, 0, 2, 29, 0);
        observe(book, 42, 0, 3, 11, 0);
        observe(book, 43, 1, 0, 19, 0);
        observe(book, 44, 2, 5, 19, 0);
        observe(book, 45, 2, 4, 4, 1);
        observe(book, 46, 1, 2, 16, 0);
        observe(book, 47, 1, 3, 11, 0);
        observe(book, 48, 0, 0, 31, 0);
        observe(book, 49, 2, 5, 21, 0);
        observe(book, 50, 2, 4, 9, 1);
        observe(book, 51, 0, 2, 3, 0);
        observe(book, 52, 0, 3, 1, 0);
        observe(book, 53, 1, 0, 8, 0);
        observe(book, 54, 2, 5, 25, 0);
        observe(book, 55, 2, 4, 8, 1);
        observe(book, 56, 1, 2, 19, 0);
        observe(book, 57, 1, 3, 10, 0);
        observe(book, 58, 0, 0, 39, 0);
        observe(book, 59, 2, 5, 28, 0);
        observe(book, 60, 2, 4, 6, 1);
        observe(book, 61, 0, 2, 12, 0);
        observe(book, 62, 0, 3, 2, 0);
    }
}
