// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./Cohort.sol";
contract Recorder {
    event Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d);
    event CohortState(uint256 step,bool afterOperation,bool valued,bytes values);
    event FinancialAction(uint256 step,address actor,bytes input,bool committed,bytes returned);
    mapping(uint256=>int256[]) private beforeState;
    mapping(uint256=>int256[]) private afterState;
    mapping(uint256=>bool) private accepted;
    mapping(uint256=>bool) private unchanged;
    Cohort private cohort;
    function magnitude(int256 value,bool negative) private pure returns(uint256) {
        return negative ? (value<0?uint256(-value):0) : (value>0?uint256(value):0);
    }
    function capture(uint256 step,bool afterOperation,uint256[2] memory marks,bool valued) private {
        int256[] memory values=valued?cohort.snapshot(marks):cohort.state();
        if(afterOperation)afterState[step]=values;else beforeState[step]=values;
        bytes memory packed;
        for(uint256 i;i<values.length;i++){
            require(values[i]>=type(int128).min&&values[i]<=type(int128).max,"packing");
            packed=bytes.concat(packed,bytes16(uint128(int128(values[i]))));
        }
        emit CohortState(step,afterOperation,valued,packed);
    }
    function action(uint256 step,bytes memory input,uint256[2] memory marks,bool valued) private {
        bytes32 beforeStored=keccak256(abi.encode(cohort.state()));
        capture(step,false,marks,valued);
        (bool ok,bytes memory returned)=address(cohort).call(input);
        accepted[step]=ok;
        unchanged[step]=beforeStored==keccak256(abi.encode(cohort.state()));
        emit FinancialAction(step,address(this),input,ok,returned);
        capture(step,true,marks,valued);
    }
    function test_RecordObservations() public {
        int256[2][2] memory q=[[int256(3),int256(-1)],[int256(-2),int256(1)]];
        cohort=new Cohort([uint256(20),uint256(80)],7,q);
        action(1,hex"f3ebc7dc000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000640000000000000000000000000000000000000000000000000000000000000064",[uint256(100),uint256(100)],true);
        action(2,hex"f3ebc7dc000000000000000000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000000640000000000000000000000000000000000000000000000000000000000000064",[uint256(100),uint256(100)],true);
        action(3,hex"462316a50000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000320000000000000000000000000000000000000000000000000000000000000082",[uint256(50),uint256(130)],true);
        action(4,hex"462316a50000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000320000000000000000000000000000000000000000000000000000000000000082",[uint256(50),uint256(130)],true);
        action(5,hex"f3ebc7dc000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000320000000000000000000000000000000000000000000000000000000000000082",[uint256(50),uint256(130)],true);
        action(6,hex"462316a50000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000000320000000000000000000000000000000000000000000000000000000000000082",[uint256(50),uint256(130)],true);
        action(7,hex"462316a50000000000000000000000000000000000000000000000000000000000000001000000000000000000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000000320000000000000000000000000000000000000000000000000000000000000082",[uint256(50),uint256(130)],true);
        action(8,hex"9a7c01470000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000000320000000000000000000000000000000000000000000000000000000000000082",[uint256(50),uint256(130)],true);
        emit Observation(1,(accepted[1]?1:0),0,0,0);
        emit Observation(2,(unchanged[1]?1:0),0,0,0);
        emit Observation(3,(accepted[2]?1:0),0,0,0);
        emit Observation(4,(unchanged[2]?1:0),0,0,0);
        emit Observation(5,(accepted[3]?1:0),0,0,0);
        emit Observation(6,(unchanged[3]?1:0),0,0,0);
        emit Observation(7,(accepted[4]?1:0),0,0,0);
        emit Observation(8,(unchanged[4]?1:0),0,0,0);
        emit Observation(9,(accepted[5]?1:0),0,0,0);
        emit Observation(10,(unchanged[5]?1:0),0,0,0);
        emit Observation(11,(accepted[6]?1:0),0,0,0);
        emit Observation(12,(unchanged[6]?1:0),0,0,0);
        emit Observation(13,(accepted[7]?1:0),0,0,0);
        emit Observation(14,(unchanged[7]?1:0),0,0,0);
        emit Observation(15,(accepted[8]?1:0),0,0,0);
        emit Observation(16,(unchanged[8]?1:0),0,0,0);
        emit Observation(17,magnitude(beforeState[3][34],true),0,0,0);
        emit Observation(18,magnitude(beforeState[3][35],true),0,0,0);
        emit Observation(19,uint256(beforeState[3][39]),0,0,0);
        emit Observation(20,magnitude(afterState[3][13],false),0,0,0);
        emit Observation(21,uint256(afterState[3][19]),0,0,0);
        emit Observation(22,uint256(afterState[3][7]),0,0,0);
        emit Observation(23,uint256(afterState[3][8]),0,0,0);
        emit Observation(24,magnitude(afterState[3][10],false),0,0,0);
        emit Observation(25,magnitude(afterState[3][14],false),0,0,0);
        emit Observation(26,magnitude(afterState[3][15],true),0,0,0);
        emit Observation(27,uint256(afterState[3][17]),0,0,0);
        emit Observation(28,magnitude(afterState[3][34],true),0,0,0);
        emit Observation(29,magnitude(afterState[3][35],true),0,0,0);
        emit Observation(30,uint256(afterState[3][39]),0,0,0);
        emit Observation(31,uint256(afterState[3][40]),0,0,0);
        emit Observation(32,magnitude(afterState[3][44],false),0,0,0);
        emit Observation(33,uint256(afterState[6][19]),0,0,0);
        emit Observation(34,uint256(afterState[6][8]),0,0,0);
        emit Observation(35,magnitude(afterState[6][10],false),0,0,0);
        emit Observation(36,uint256(afterState[6][40]),0,0,0);
        emit Observation(37,magnitude(afterState[6][50],false),0,0,0);
    }
}
