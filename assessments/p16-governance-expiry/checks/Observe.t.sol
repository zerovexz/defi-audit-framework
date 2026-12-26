// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Council, LocalClock} from "../contracts/Council.sol";

contract FixtureClock is LocalClock {
    uint64 public tick;
    address private immutable operator = msg.sender;

    function advanceTo(uint64 next) external {
        require(msg.sender == operator && next >= tick);
        tick = next;
    }
}

contract SecondVoter {
    function vote(Council council, uint64 id) external { council.vote(id); }
}

contract ObserveProposalExpiry {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        FixtureClock clock = new FixtureClock();
        SecondVoter voter = new SecondVoter();
        Council council = new Council(clock, address(this), address(voter), address(1), address(2));
        clock.advanceTo(20);
        uint64 lastTick = approved(council, voter, 70);
        uint64 expired = approved(council, voter, 80);
        uint64 cancelled = approved(council, voter, 90);
        clock.advanceTo(24);
        emit Observation(1, executes(council, lastTick) ? 1 : 0, 0, 0, 0);
        clock.advanceTo(35);
        emit Observation(2, executes(council, lastTick) ? 1 : 0, 1, 0, 0);
        emit Observation(3, council.policy().limit(), 70, 0, 0);
        council.cancel(cancelled);
        emit Observation(4, executes(council, cancelled) ? 1 : 0, 0, 0, 0);
        clock.advanceTo(36);
        emit Observation(5, executes(council, expired) ? 1 : 0, 0, 0, 0);
        emit Observation(6, council.policy().limit(), 70, 0, 0);
        (,,,, bool closed) = council.proposals(expired);
        emit Observation(7, closed ? 1 : 0, 0, 0, 0);
    }

    function approved(Council council, SecondVoter voter, uint64 limit) private returns (uint64 id) {
        id = council.propose(limit);
        council.vote(id);
        voter.vote(council, id);
        council.queue(id);
    }

    function executes(Council council, uint64 id) private returns (bool success) {
        (success,) = address(council).call(abi.encodeCall(council.execute, (id)));
    }
}
