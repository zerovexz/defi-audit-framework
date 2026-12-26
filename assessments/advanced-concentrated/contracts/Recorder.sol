// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./RangePool.sol";

contract RangeActor {
    function approve(Asset token,address spender) external {token.approve(spender,type(uint256).max);}
    function callPool(address pool,bytes memory input) external returns(bool,bytes memory){return pool.call(input);}
}

contract Recorder {
    event Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d);
    event FinancialState(uint256 step,bool afterOperation,uint256[] values);
    event FinancialAction(uint256 step,address actor,bytes input,bool committed,bytes returned);
    uint256[22][19] private recorded;
    bool[19] private accepted;
    RangePool private pool;

    function capture(uint256 step,bool afterOperation) private {
        uint256[] memory state=pool.snapshot();
        emit FinancialState(step,afterOperation,state);
        if(afterOperation){for(uint256 i;i<22;i++)recorded[step][i]=state[i];}
    }
    function action(uint256 step,RangeActor actor,bytes memory input) private {
        capture(step,false);
        (bool ok,bytes memory returned)=actor.callPool(address(pool),input);
        accepted[step]=ok;
        emit FinancialAction(step,address(actor),input,ok,returned);
        capture(step,true);
    }
    function test_RecordObservations() public {
        Asset x=new Asset();Asset y=new Asset();
        RangeActor a=new RangeActor();RangeActor b=new RangeActor();RangeActor t=new RangeActor();
        x.mint(address(a),10000);x.mint(address(b),10000);x.mint(address(t),10000);
        y.mint(address(a),10000);y.mint(address(b),10000);y.mint(address(t),10000);
        pool=new RangePool(address(x),address(y),address(a),address(b),address(t));
        a.approve(x,address(pool));a.approve(y,address(pool));b.approve(x,address(pool));b.approve(y,address(pool));
        t.approve(x,address(pool));t.approve(y,address(pool));
        capture(0,false);
        action(1,a,abi.encodeCall(pool.bootstrap,()));
        action(2,t,abi.encodeCall(pool.move,(2000000,606,0)));
        action(3,t,abi.encodeCall(pool.move,(2500000,1212,0)));
        action(4,t,abi.encodeCall(pool.move,(1250000,606,0)));
        action(5,t,abi.encodeCall(pool.move,(1400000,181,0)));
        action(6,t,abi.encodeCall(pool.move,(900000,181,0)));
        action(7,t,abi.encodeCall(pool.move,(1400000,181,0)));
        action(8,t,abi.encodeCall(pool.move,(1500000,120,0)));
        action(9,t,abi.encodeCall(pool.move,(1500000,121,58)));
        action(10,a,abi.encodeCall(pool.claim,(0,5)));
        action(11,a,abi.encodeCall(pool.claim,(0,4)));
        action(12,a,abi.encodeCall(pool.claim,(1,7)));
        action(13,b,abi.encodeCall(pool.claim,(0,2)));
        action(14,b,abi.encodeCall(pool.claim,(1,12)));
        action(15,a,abi.encodeCall(pool.claim,(0,4)));
        action(16,a,abi.encodeCall(pool.claim,(1,7)));
        action(17,b,abi.encodeCall(pool.claim,(0,2)));
        action(18,b,abi.encodeCall(pool.claim,(1,12)));
        uint256 index;
        for(uint256 step=1;step<=18;step++)emit Observation(++index,accepted[step]?1:0,0,0,0);
        for(uint256 step=2;step<=5;step++){
            for(uint256 field=4;field<=7;field++)emit Observation(++index,recorded[step][field],0,0,0);
        }
        for(uint256 field;field<22;field++)emit Observation(++index,recorded[18][field],0,0,0);
    }
}
