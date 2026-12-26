// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./StablePool.sol";
contract StableActor {
    function approve(Asset asset,address pool) external { asset.approve(pool,1000000000); }
    function invoke(address target,bytes calldata data) external returns(bool,bytes memory) { return target.call(data); }
}
contract Recorder {
    event Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d);
    event StableState(uint256 step,bool afterOperation,uint256[] values);
    event FinancialAction(uint256 step,address actor,bytes input,bool committed,bytes returned);
    StablePool private pool;
    mapping(uint256=>uint256[]) private recorded;
    function capture(uint256 step,bool afterOperation) private {
        uint256[] memory values=pool.snapshot();
        emit StableState(step,afterOperation,values);
        if(afterOperation)recorded[step]=values;
    }
    function action(uint256 step,StableActor actor,bytes memory input) private {
        capture(step,false);
        (bool ok,bytes memory returned)=actor.invoke(address(pool),input);
        emit FinancialAction(step,address(actor),input,ok,returned);
        capture(step,true);
    }
    function test_RecordObservations() public {
        StableActor a=new StableActor();StableActor b=new StableActor();StableActor t=new StableActor();
        Asset x=new Asset(address(a),address(b),address(t));Asset y=new Asset(address(a),address(b),address(t));
        pool=new StablePool(address(x),address(y),address(a),address(b),address(t));
        a.approve(x,address(pool));a.approve(y,address(pool));b.approve(x,address(pool));b.approve(y,address(pool));
        t.approve(x,address(pool));t.approve(y,address(pool));
        capture(0,false);
        action(1,a,hex"fb969b0a");
        action(2,b,hex"f3ce733a0000000000000000000000000000000000000000000000000000000000000bb800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000");
        action(3,t,hex"9d9892cd000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000650000000000000000000000000000000000000000000000000000000000000000");
        action(4,t,hex"9d9892cd000000000000000000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000003e90000000000000000000000000000000000000000000000000000000000000000");
        action(5,b,hex"39d8ad70000000000000000000000000000000000000000000000000000000000000000300000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000");
        action(6,a,hex"f3ce733a000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000009c40000000000000000000000000000000000000000000000000000000000000000");
        action(7,t,hex"9d9892cd000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000001330000000000000000000000000000000000000000000000000000000000000000");
        action(8,a,hex"c349026300000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000001");
        action(9,b,hex"c349026300000000000000000000000000000000000000000000000000000000000000010000000000000000000000000000000000000000000000000000000000000001");
        action(10,b,hex"39d8ad700000000000000000000000000000000000000000000000000000000000000bb100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000");
        action(11,b,hex"c349026300000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000001");
        action(12,a,hex"c349026300000000000000000000000000000000000000000000000000000000000000010000000000000000000000000000000000000000000000000000000000000001");
        action(13,t,hex"9d9892cd000000000000000000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000000660000000000000000000000000000000000000000000000000000000000000000");
        action(14,t,hex"9d9892cd000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000010000000000000000000000000000000000000000000000000000000000000000");
        action(15,t,hex"9d9892cd00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000064000000000000000000000000000000000000000000000000000000003b9aca00");
        action(16,b,hex"39d8ad70000000000000000000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000");
        action(17,t,hex"f3ce733a000000000000000000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000");
        action(18,b,hex"c349026300000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002");
        action(19,a,hex"39d8ad7000000000000000000000000000000000000000000000000000000000000038a300000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000");
        emit Observation(1,recorded[1][2],0,0,0);
        emit Observation(2,recorded[1][3],0,0,0);
        emit Observation(3,recorded[1][12],0,0,0);
        emit Observation(4,recorded[2][2],0,0,0);
        emit Observation(5,recorded[2][3],0,0,0);
        emit Observation(6,recorded[2][12],0,0,0);
        emit Observation(7,recorded[3][2],0,0,0);
        emit Observation(8,recorded[3][3],0,0,0);
        emit Observation(9,recorded[3][19],0,0,0);
        emit Observation(10,recorded[4][2],0,0,0);
        emit Observation(11,recorded[4][3],0,0,0);
        emit Observation(12,recorded[4][18],0,0,0);
        emit Observation(13,recorded[5][2],0,0,0);
        emit Observation(14,recorded[5][3],0,0,0);
        emit Observation(15,recorded[5][12],0,0,0);
        emit Observation(16,recorded[6][2],0,0,0);
        emit Observation(17,recorded[6][3],0,0,0);
        emit Observation(18,recorded[6][12],0,0,0);
        emit Observation(19,recorded[7][2],0,0,0);
        emit Observation(20,recorded[7][3],0,0,0);
        emit Observation(21,recorded[7][19],0,0,0);
        emit Observation(22,recorded[8][2],0,0,0);
        emit Observation(23,recorded[8][3],0,0,0);
        emit Observation(24,recorded[8][12],0,0,0);
        emit Observation(25,recorded[9][2],0,0,0);
        emit Observation(26,recorded[9][3],0,0,0);
        emit Observation(27,recorded[9][12],0,0,0);
        emit Observation(28,recorded[10][2],0,0,0);
        emit Observation(29,recorded[10][3],0,0,0);
        emit Observation(30,recorded[10][12],0,0,0);
        emit Observation(31,recorded[11][2],0,0,0);
        emit Observation(32,recorded[11][3],0,0,0);
        emit Observation(33,recorded[11][12],0,0,0);
        emit Observation(34,recorded[12][2],0,0,0);
        emit Observation(35,recorded[12][3],0,0,0);
        emit Observation(36,recorded[12][12],0,0,0);
        emit Observation(37,recorded[13][2],0,0,0);
        emit Observation(38,recorded[13][3],0,0,0);
        emit Observation(39,recorded[13][18],0,0,0);
        emit Observation(40,recorded[14][2],0,0,0);
        emit Observation(41,recorded[14][3],0,0,0);
        emit Observation(42,recorded[14][19],0,0,0);
        emit Observation(43,recorded[15][2],0,0,0);
        emit Observation(44,recorded[15][3],0,0,0);
        emit Observation(45,recorded[15][19],0,0,0);
        emit Observation(46,recorded[16][2],0,0,0);
        emit Observation(47,recorded[16][3],0,0,0);
        emit Observation(48,recorded[16][12],0,0,0);
        emit Observation(49,recorded[17][2],0,0,0);
        emit Observation(50,recorded[17][3],0,0,0);
        emit Observation(51,recorded[17][12],0,0,0);
        emit Observation(52,recorded[18][2],0,0,0);
        emit Observation(53,recorded[18][3],0,0,0);
        emit Observation(54,recorded[18][12],0,0,0);
        emit Observation(55,recorded[19][2],0,0,0);
        emit Observation(56,recorded[19][3],0,0,0);
        emit Observation(57,recorded[19][12],0,0,0);
    }
}
