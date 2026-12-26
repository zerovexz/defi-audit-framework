// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {Facility} from "../contracts/Facility.sol";

contract GeneratedObserver {
    event Observation(uint256 row, uint256 value, uint256 aux, uint256 c, uint256 d);
    function read(address target, bytes memory data) private view returns (uint256 observed) {
        (bool ok, bytes memory output) = target.staticcall(data);
        require(ok && output.length == 32);
        observed = abi.decode(output, (uint256));
    }
    function test_RecordObservations() external {
        Facility book = new Facility();
        uint256 row;
        address component0 = address(uint160(read(address(book), abi.encodeWithSignature("custody()"))));
        emit Observation(++row, read(component0, abi.encodeWithSignature("balance(uint256)", uint256(0))), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("balance(uint256)", uint256(1))), 0, 0, 0);
        (bool ok0,) = address(book).call(abi.encodeWithSignature("advance(uint256,uint256)", uint256(30), uint256(31)));
        emit Observation(++row, ok0 ? 1 : 0, 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("balance(uint256)", uint256(0))), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("balance(uint256)", uint256(1))), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("sent()")), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("returned()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("receiptSent()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("receiptReturned()")), 0, 0, 0);
        (bool ok1,) = address(book).call(abi.encodeWithSignature("advance(uint256,uint256)", uint256(30), uint256(30)));
        emit Observation(++row, ok1 ? 1 : 0, 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("balance(uint256)", uint256(0))), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("balance(uint256)", uint256(1))), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("sent()")), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("returned()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("receiptSent()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("receiptReturned()")), 0, 0, 0);
        (bool ok2,) = address(book).call(abi.encodeWithSignature("advance(uint256,uint256)", uint256(17), uint256(19)));
        emit Observation(++row, ok2 ? 1 : 0, 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("balance(uint256)", uint256(0))), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("balance(uint256)", uint256(1))), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("sent()")), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("returned()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("receiptSent()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("receiptReturned()")), 0, 0, 0);
    }
}
