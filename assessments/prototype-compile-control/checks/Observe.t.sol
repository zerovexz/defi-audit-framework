// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {Book} from "../contracts/Book.sol";
contract Observe {
    event Observation(uint256 row,uint256 value,uint256 a,uint256 b,uint256 c);
    function test_RecordObservations() external { emit Observation(1,(new Book()).balance(),0,0,0); }
}
