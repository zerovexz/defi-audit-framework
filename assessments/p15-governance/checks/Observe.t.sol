// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Council, LocalClock, PolicyState} from "../contracts/Council.sol";

contract FixtureClock is LocalClock {
    uint64 public tick;
    address private immutable curator = msg.sender;
    function set(uint64 value) external { require(msg.sender == curator && value >= tick); tick = value; }
}

contract FixtureRole {
    function attempt(address target, bytes memory input) external returns (bool) {
        (bool success,) = target.call(input);
        return success;
    }
}

contract ObserveCouncil {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        FixtureClock clock = new FixtureClock();
        FixtureRole voter = new FixtureRole();
        FixtureRole guardian = new FixtureRole();
        FixtureRole recovery = new FixtureRole();
        Council council = new Council(clock, address(this), address(voter), address(guardian), address(recovery));
        clock.set(20);
        runProposal(council, voter, clock);
        runEmergency(council.policy(), guardian, recovery);
    }

    function runProposal(Council council, FixtureRole voter, FixtureClock clock) private {
        uint64 id = council.propose(75);
        council.vote(id);
        (bool queuedEarly,) = address(council).call(abi.encodeCall(council.queue, (id)));
        emit Observation(1, queuedEarly ? 1 : 0, 0, 0, 0);
        (bool votedTwice,) = address(council).call(abi.encodeCall(council.vote, (id)));
        emit Observation(2, votedTwice ? 1 : 0, 0, 0, 0);
        require(voter.attempt(address(council), abi.encodeCall(council.vote, (id))));
        (,, uint64 votes,,) = council.proposals(id);
        emit Observation(3, votes, 2, 1, 0);
        council.queue(id);
        clock.set(24);
        (bool early,) = address(council).call(abi.encodeCall(council.execute, (id)));
        emit Observation(4, early ? 1 : 0, 0, 0, 0);
        emit Observation(5, council.policy().limit(), 50, 0, 0);
        clock.set(25);
        council.execute(id);
        emit Observation(6, council.policy().limit(), 75, 0, 0);
        (bool twice,) = address(council).call(abi.encodeCall(council.execute, (id)));
        emit Observation(7, twice ? 1 : 0, 0, 0, 0);
        uint64 cancelled = council.propose(9);
        council.vote(cancelled);
        require(voter.attempt(address(council), abi.encodeCall(council.vote, (cancelled))));
        council.queue(cancelled);
        council.cancel(cancelled);
        clock.set(30);
        (bool afterCancel,) = address(council).call(abi.encodeCall(council.execute, (cancelled)));
        emit Observation(8, afterCancel ? 1 : 0, 0, 0, 0);
        emit Observation(9, council.policy().limit(), 75, 0, 0);
    }

    function runEmergency(PolicyState policy, FixtureRole guardian, FixtureRole recovery) private {
        (bool unapproved,) = address(policy).call(abi.encodeCall(policy.pause, ()));
        emit Observation(10, unapproved ? 1 : 0, 0, 0, 0);
        require(guardian.attempt(address(policy), abi.encodeCall(policy.pause, ())));
        emit Observation(11, policy.canFund(30) ? 1 : 0, 0, 0, 0);
        emit Observation(12, guardian.attempt(address(policy), abi.encodeCall(policy.restore, ())) ? 1 : 0, 0, 0, 0);
        emit Observation(13, recovery.attempt(address(policy), abi.encodeCall(policy.setLimit, (100))) ? 1 : 0, 0, 0, 0);
        require(recovery.attempt(address(policy), abi.encodeCall(policy.restore, ())));
        emit Observation(14, policy.canFund(30) ? 1 : 0, 1, 0, 0);
        emit Observation(15, policy.limit(), 75, 0, 0);
    }
}
