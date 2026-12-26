// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

interface LocalClock {
    function tick() external view returns (uint64);
}

contract PolicyState {
    address public immutable council = msg.sender;
    address public immutable guardian;
    address public immutable recovery;
    uint64 public limit = 50;
    bool public paused;

    constructor(address pauseRole, address restoreRole) {
        require(pauseRole != restoreRole && pauseRole != address(0) && restoreRole != address(0));
        guardian = pauseRole;
        recovery = restoreRole;
    }

    function setLimit(uint64 value) external {
        require(msg.sender == council && value > 0 && value <= 100);
        limit = value;
    }

    function pause() external {
        require(msg.sender == guardian && !paused);
        paused = true;
    }

    function restore() external {
        require(msg.sender == recovery && paused);
        paused = false;
    }

    function canFund(uint64 units) external view returns (bool) {
        return !paused && units <= limit;
    }
}

contract Council {
    struct Proposal {
        address proposer;
        uint64 limit;
        uint64 votes;
        uint64 readyAt;
        bool closed;
    }

    LocalClock public immutable clock;
    PolicyState public immutable policy;
    uint64 public next = 1;
    mapping(address => uint64) public votingPower;
    mapping(uint64 => Proposal) public proposals;
    mapping(uint64 => mapping(address => bool)) public voted;

    constructor(LocalClock control, address governorA, address governorB, address guardian, address recovery) {
        require(governorA != governorB && governorA != address(0) && governorB != address(0));
        clock = control;
        policy = new PolicyState(guardian, recovery);
        votingPower[governorA] = 2;
        votingPower[governorB] = 1;
    }

    function propose(uint64 nextLimit) external returns (uint64 id) {
        require(votingPower[msg.sender] > 0 && nextLimit > 0 && nextLimit <= 100);
        id = next++;
        proposals[id] = Proposal(msg.sender, nextLimit, 0, 0, false);
    }

    function vote(uint64 id) external {
        Proposal storage proposal = proposals[id];
        require(proposal.proposer != address(0) && !proposal.closed && proposal.readyAt == 0
                && votingPower[msg.sender] > 0 && !voted[id][msg.sender]);
        voted[id][msg.sender] = true;
        proposal.votes += votingPower[msg.sender];
    }

    function queue(uint64 id) external {
        Proposal storage proposal = proposals[id];
        require(!proposal.closed && proposal.votes >= 3 && proposal.readyAt == 0);
        proposal.readyAt = clock.tick() + 5;
    }

    function execute(uint64 id) external {
        Proposal storage proposal = proposals[id];
        uint64 tick = clock.tick();
        require(!proposal.closed && proposal.readyAt > 0 && tick >= proposal.readyAt && tick - proposal.readyAt <= 10);
        proposal.closed = true;
        policy.setLimit(proposal.limit);
    }

    function cancel(uint64 id) external {
        Proposal storage proposal = proposals[id];
        require(msg.sender == proposal.proposer && !proposal.closed);
        proposal.closed = true;
    }
}
