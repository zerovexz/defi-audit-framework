// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "../contracts/EpochRewards.sol";

contract Actor {
    function claim(EpochRewards e) external { e.claim(); }
    function change(EpochRewards e) external { e.reweight(1, 1); }
}
contract Observe {
    event Observation(uint index, uint observed, uint a, uint b, uint c);
    uint index;
    function put(uint actual, uint expected) internal {
        index++;
        emit Observation(index, actual, expected, 0, 0);
    }
    function snapshot(EpochRewards e, uint[7] memory expected) internal {
        put(e.cash(), expected[0]);
        put(e.liability(), expected[1]);
        put(e.accruedA(), expected[2]);
        put(e.accruedB(), expected[3]);
        put(e.paidA(), expected[4]);
        put(e.paidB(), expected[5]);
        put(e.epoch(), expected[6]);
    }
    function test_RecordObservations() external {
        Actor a = new Actor();
        Actor b = new Actor();
        EpochRewards e = new EpochRewards(address(a), address(b), 2, 3);
        e.fund(200);
        e.allocate(101);
        snapshot(e, [uint(200),101,40,61,0,0,1]);
        e.reweight(3, 1);
        snapshot(e, [uint(200),101,40,61,0,0,1]);
        e.allocate(59);
        snapshot(e, [uint(200),160,84,76,0,0,2]);
        (bool ok,) = address(e).call(abi.encodeCall(e.allocate, (41)));
        put(ok ? 1 : 0, 0);
        put(e.liability(), 160);
        put(e.epoch(), 2);
        (ok,) = address(a).call(abi.encodeCall(a.change, (e)));
        put(ok ? 1 : 0, 0);
        put(e.weightA(), 3);
        a.claim(e);
        snapshot(e, [uint(116),76,0,76,84,0,2]);
        (ok,) = address(a).call(abi.encodeCall(a.claim, (e)));
        put(ok ? 1 : 0, 0);
        put(e.paidA(), 84);
        e.reweight(1, 1);
        e.allocate(11);
        snapshot(e, [uint(116),87,5,82,84,0,3]);
        b.claim(e);
        snapshot(e, [uint(34),5,5,0,84,82,3]);
        a.claim(e);
        snapshot(e, [uint(29),0,0,0,89,82,3]);
        EpochRewardsOpposed opposed = new EpochRewardsOpposed(address(a), address(b), 2, 3);
        opposed.fund(200);
        opposed.allocate(101);
        opposed.reweight(3, 1);
        put(opposed.accruedA(), 40);
        put(opposed.accruedB(), 61);
    }
}
