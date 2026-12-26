// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Ownable2Step, Ownable} from "../contracts/access/Ownable2Step.sol";

contract Authority is Ownable2Step {
    constructor() Ownable(msg.sender) {}
}

contract Candidate {
    function accept(Authority authority) external returns (bool) {
        (bool success,) = address(authority).call(abi.encodeCall(authority.acceptOwnership, ()));
        return success;
    }
}

contract ObserveAuthority {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        Authority authority = new Authority();
        Candidate candidate = new Candidate();
        Candidate other = new Candidate();
        authority.transferOwnership(address(candidate));
        emit Observation(1, uint160(authority.owner()), uint160(address(this)), 0, 0);
        emit Observation(2, other.accept(authority) ? 1 : 0, 0, 0, 0);
        emit Observation(3, candidate.accept(authority) ? 1 : 0, 1, 0, 0);
        emit Observation(4, uint160(authority.owner()), uint160(address(candidate)), 0, 0);
        emit Observation(5, uint160(authority.pendingOwner()), 0, 0, 0);
    }
}
