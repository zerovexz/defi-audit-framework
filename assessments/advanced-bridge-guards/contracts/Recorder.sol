// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import "./Bridge.sol";

contract BookProbeCaller {
    Bridge private immutable bridge;

    constructor(Bridge bridge_) {
        bridge = bridge_;
    }

    function forward(bool sourceSide, bytes calldata input)
        external returns (bool committed, bytes memory returned)
    {
        address target = sourceSide
            ? address(bridge.source())
            : address(bridge.destination());
        return target.call(input);
    }
}

contract Recorder {
    event BookState(uint256 index, bool afterOperation, uint256[] values);
    event BookProbe(
        uint256 index, uint256 method, bool outsider,
        address bridge, address target, address actor,
        address coordinator, address owner, bytes input,
        bool committed, bytes returned
    );
    event Observation(uint256 index, uint256 actual, uint256 b, uint256 c, uint256 d);

    struct Probe {
        uint256 index;
        uint256 method;
        bool outsider;
        Bridge bridge;
        address target;
        address actor;
        address coordinator;
        address owner;
        bytes input;
        bool committed;
        bytes returned;
    }

    function test_RecordObservations() external {
        for (uint256 method = 0; method < 11; ++method) {
            _record(method * 2, method, false);
            _record(method * 2 + 1, method, true);
        }
    }

    function _record(uint256 index, uint256 method, bool outsider) private {
        Probe memory p;
        p.index = index;
        p.method = method;
        p.outsider = outsider;
        p.bridge = new Bridge();
        _prepare(p.bridge, _prefix(method));
        p.target = method < 7
            ? address(p.bridge.source())
            : address(p.bridge.destination());
        p.coordinator = method < 7
            ? p.bridge.source().coordinator()
            : p.bridge.destination().coordinator();
        p.owner = p.bridge.owner();
        p.input = _input(method);
        BookProbeCaller caller;
        if (outsider) {
            caller = new BookProbeCaller(p.bridge);
            p.actor = address(caller);
        } else {
            p.actor = address(this);
        }

        emit BookState(index, false, p.bridge.snapshot());
        if (outsider) {
            (p.committed, p.returned) = caller.forward(method < 7, p.input);
        } else {
            (p.committed, p.returned) = p.target.call(p.input);
        }
        _emitProbe(p);
        emit BookState(index, true, p.bridge.snapshot());
        emit Observation(index, p.committed ? 1 : 0, method, outsider ? 1 : 0, 0);
    }

    function _emitProbe(Probe memory p) private {
        emit BookProbe(
            p.index, p.method, p.outsider,
            address(p.bridge), p.target, p.actor,
            p.coordinator, p.owner, p.input,
            p.committed, p.returned
        );
    }

    function _prefix(uint256 method) private pure returns (uint256) {
        if (method == 0) return 0;
        if (method == 1 || method == 7) return 1;
        if (method == 2 || method == 5 || method == 8) return 2;
        if (method == 3 || method == 9) return 3;
        if (method == 4 || method == 10) return 4;
        return 5;
    }

    function _prepare(Bridge bridge, uint256 stage) private {
        if (stage >= 1) bridge.lock(0, 0, 17);
        if (stage >= 2) bridge.deliver(0, 11, 22, 1);
        if (stage >= 3) {
            bridge.advance(2);
            bridge.finalize(0, true);
        }
        if (stage >= 4) bridge.activate(0);
        if (stage >= 5) bridge.burn(0);
    }

    function _input(uint256 method) private pure returns (bytes memory) {
        if (method == 0)
            return abi.encodeWithSignature("lock(uint256,uint256,uint256,uint256)", 0, 0, 17, 0);
        if (method == 1) return abi.encodeWithSignature("deliver(uint256)", 0);
        if (method == 2) return abi.encodeWithSignature("finalize(uint256)", 0);
        if (method == 3) return abi.encodeWithSignature("activate(uint256)", 0);
        if (method == 4) return abi.encodeWithSignature("burn(uint256)", 0);
        if (method == 5) return abi.encodeWithSignature("invalidate(uint256)", 0);
        if (method == 6) return abi.encodeWithSignature("redeem(uint256)", 0);
        if (method == 7) return abi.encodeWithSignature("deliver(uint256,uint256)", 0, 17);
        if (method == 8) return abi.encodeWithSignature("invalidate(uint256,uint256)", 0, 17);
        if (method == 9) return abi.encodeWithSignature("activate(uint256,uint256)", 0, 17);
        return abi.encodeWithSignature("burn(uint256,uint256)", 0, 17);
    }
}
