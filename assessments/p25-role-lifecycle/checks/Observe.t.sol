// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Delegation, ScheduledParameter} from "../contracts/Delegation.sol";
import {RateBook} from "../contracts/RateBook.sol";
import {ReserveBook} from "../contracts/ReserveBook.sol";

contract TestDelegate {
    function run(address target, bytes memory data) external returns (uint256) {
        (bool success,) = target.call(data);
        return success ? 1 : 0;
    }
}

contract ObserveRoleLifecycle {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);
    uint256 private row;

    function test_RecordObservations() external {
        Delegation registry = new Delegation();
        RateBook rate = new RateBook(registry);
        ReserveBook reserve = new ReserveBook(registry);
        TestDelegate delegated = new TestDelegate();
        registry.grantRole(registry.DELEGATE(), address(delegated));
        schedule(rate, delegated, 7, 100);
        schedule(reserve, delegated, 27, 100);
        record(delegated.run(address(rate), abi.encodeCall(rate.applyChange, (102))), 0);
        record(delegated.run(address(reserve), abi.encodeCall(reserve.applyChange, (102))), 0);
        registry.revokeRole(registry.DELEGATE(), address(delegated));
        record(delegated.run(address(rate), abi.encodeCall(rate.applyChange, (103))), 0);
        record(delegated.run(address(reserve), abi.encodeCall(reserve.applyChange, (103))), 0);
        record(rate.rate(), 2);
        record(reserve.reserve(), 20);
        registry.grantRole(registry.DELEGATE(), address(delegated));
        record(delegated.run(address(rate), abi.encodeCall(rate.applyChange, (104))), 0);
        record(delegated.run(address(reserve), abi.encodeCall(reserve.applyChange, (104))), 0);
        schedule(rate, delegated, 9, 105);
        schedule(reserve, delegated, 31, 105);
        record(delegated.run(address(rate), abi.encodeCall(rate.applyChange, (108))), 1);
        record(delegated.run(address(reserve), abi.encodeCall(reserve.applyChange, (110))), 1);
        record(rate.rate(), 9);
        record(reserve.reserve(), 31);
        record(delegated.run(address(rate), abi.encodeCall(rate.applyChange, (108))), 0);
        schedule(reserve, delegated, 40, 111);
        record(delegated.run(address(reserve), abi.encodeCall(reserve.applyChange, (117))), 0);
        record(reserve.reserve(), 31);
        record(registry.epochs(address(delegated)), 1);
    }

    function schedule(ScheduledParameter book, TestDelegate delegated, uint128 value, uint64 tick) private {
        require(delegated.run(address(book), abi.encodeCall(book.schedule, (value, tick))) == 1);
    }

    function record(uint256 observed, uint256 expected) private {
        emit Observation(++row, observed, expected, 0, 0);
    }
}
