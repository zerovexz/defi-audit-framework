// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./Book.sol";
contract Recorder {
    event Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d);
    event State(uint256 step,bool afterOperation,uint256[8] values);
    event Action(uint256 step,uint256 who,uint256 op,uint256 amount,bool accepted,bytes returned);
    function test_RecordObservations() public {
        Book book=new Book();uint256[8] memory state;
        emit State(0,false,book.snapshot());
        emit State(1,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(0,0,41)));
        emit Action(1,0,0,41,ok,returned);state=book.snapshot();emit State(1,true,state);
        emit Observation(1,state[0],0,0,0);
        emit Observation(2,state[1],0,0,0);
        emit Observation(3,state[2],0,0,0);
        emit Observation(4,state[3],0,0,0);
        emit Observation(5,state[4],0,0,0);
        emit Observation(6,ok?1:0,0,0,0);
        }
        emit State(2,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(1,0,55)));
        emit Action(2,1,0,55,ok,returned);state=book.snapshot();emit State(2,true,state);
        emit Observation(7,state[0],0,0,0);
        emit Observation(8,state[1],0,0,0);
        emit Observation(9,state[2],0,0,0);
        emit Observation(10,state[3],0,0,0);
        emit Observation(11,state[4],0,0,0);
        emit Observation(12,ok?1:0,0,0,0);
        }
        emit State(3,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(0,0,40)));
        emit Action(3,0,0,40,ok,returned);state=book.snapshot();emit State(3,true,state);
        emit Observation(13,state[0],0,0,0);
        emit Observation(14,state[1],0,0,0);
        emit Observation(15,state[2],0,0,0);
        emit Observation(16,state[3],0,0,0);
        emit Observation(17,state[4],0,0,0);
        emit Observation(18,ok?1:0,0,0,0);
        }
        emit State(4,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(1,2,10)));
        emit Action(4,1,2,10,ok,returned);state=book.snapshot();emit State(4,true,state);
        emit Observation(19,state[0],0,0,0);
        emit Observation(20,state[1],0,0,0);
        emit Observation(21,state[2],0,0,0);
        emit Observation(22,state[3],0,0,0);
        emit Observation(23,state[4],0,0,0);
        emit Observation(24,ok?1:0,0,0,0);
        }
        emit State(5,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(1,1,10)));
        emit Action(5,1,1,10,ok,returned);state=book.snapshot();emit State(5,true,state);
        emit Observation(25,state[0],0,0,0);
        emit Observation(26,state[1],0,0,0);
        emit Observation(27,state[2],0,0,0);
        emit Observation(28,state[3],0,0,0);
        emit Observation(29,state[4],0,0,0);
        emit Observation(30,ok?1:0,0,0,0);
        }
        emit State(6,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(1,2,20)));
        emit Action(6,1,2,20,ok,returned);state=book.snapshot();emit State(6,true,state);
        emit Observation(31,state[0],0,0,0);
        emit Observation(32,state[1],0,0,0);
        emit Observation(33,state[2],0,0,0);
        emit Observation(34,state[3],0,0,0);
        emit Observation(35,state[4],0,0,0);
        emit Observation(36,ok?1:0,0,0,0);
        }
        emit State(7,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(0,1,40)));
        emit Action(7,0,1,40,ok,returned);state=book.snapshot();emit State(7,true,state);
        emit Observation(37,state[0],0,0,0);
        emit Observation(38,state[1],0,0,0);
        emit Observation(39,state[2],0,0,0);
        emit Observation(40,state[3],0,0,0);
        emit Observation(41,state[4],0,0,0);
        emit Observation(42,ok?1:0,0,0,0);
        }
        emit State(8,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(0,2,60)));
        emit Action(8,0,2,60,ok,returned);state=book.snapshot();emit State(8,true,state);
        emit Observation(43,state[0],0,0,0);
        emit Observation(44,state[1],0,0,0);
        emit Observation(45,state[2],0,0,0);
        emit Observation(46,state[3],0,0,0);
        emit Observation(47,state[4],0,0,0);
        emit Observation(48,ok?1:0,0,0,0);
        }
        emit State(9,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(1,0,1)));
        emit Action(9,1,0,1,ok,returned);state=book.snapshot();emit State(9,true,state);
        emit Observation(49,state[0],0,0,0);
        emit Observation(50,state[1],0,0,0);
        emit Observation(51,state[2],0,0,0);
        emit Observation(52,state[3],0,0,0);
        emit Observation(53,state[4],0,0,0);
        emit Observation(54,ok?1:0,0,0,0);
        }
        emit State(10,false,book.snapshot());
        {(bool ok,bytes memory returned)=address(book).call(abi.encodeCall(Book.step,(0,0,0)));
        emit Action(10,0,0,0,ok,returned);state=book.snapshot();emit State(10,true,state);
        emit Observation(55,state[0],0,0,0);
        emit Observation(56,state[1],0,0,0);
        emit Observation(57,state[2],0,0,0);
        emit Observation(58,state[3],0,0,0);
        emit Observation(59,state[4],0,0,0);
        emit Observation(60,ok?1:0,0,0,0);
        }
    }
}
