// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import {Market} from "../contracts/Market.sol";

contract GeneratedObserver {
    event Observation(uint256 row, uint256 value, uint256 aux, uint256 c, uint256 d);
    function read(address target, bytes memory data) private view returns (uint256 observed) {
        (bool ok, bytes memory output) = target.staticcall(data);
        require(ok && output.length == 32);
        observed = abi.decode(output, (uint256));
    }
    function test_RecordObservations() external {
        Market book = new Market();
        uint256 row;
        address component0 = address(uint160(read(address(book), abi.encodeWithSignature("observedFeed()"))));
        emit Observation(++row, read(component0, abi.encodeWithSignature("mark()")), 0, 0, 0);
        emit Observation(++row, read(component0, abi.encodeWithSignature("round()")), 0, 0, 0);
        (bool ok0,) = address(book).call(abi.encodeWithSignature("record(uint256)", uint256(1)));
        emit Observation(++row, ok0 ? 1 : 0, 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("mark()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("round()")), 0, 0, 0);
        (bool ok1,) = address(book).call(abi.encodeWithSignature("record(uint256)", uint256(2)));
        emit Observation(++row, ok1 ? 1 : 0, 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("mark()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("round()")), 0, 0, 0);
        (bool ok2,) = address(book).call(abi.encodeWithSignature("funding(uint256)", uint256(3)));
        emit Observation(++row, ok2 ? 1 : 0, 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("margin()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("reserve()")), 0, 0, 0);
        (bool ok3,) = address(book).call(abi.encodeWithSignature("settle(uint256,uint256)", uint256(7), uint256(2)));
        emit Observation(++row, ok3 ? 1 : 0, 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("margin()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("reserve()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("creditTotal()")), 0, 0, 0);
        (bool ok4,) = address(book).call(abi.encodeWithSignature("settle(uint256,uint256)", uint256(7), uint256(1)));
        emit Observation(++row, ok4 ? 1 : 0, 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("reserve()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("margin()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("traderPayout()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("keeperCredit(uint256)", uint256(7))), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("keeperCredit(uint256)", uint256(8))), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("creditTotal()")), 0, 0, 0);
        emit Observation(++row, read(address(book), abi.encodeWithSignature("closed()")), 0, 0, 0);
    }
}
