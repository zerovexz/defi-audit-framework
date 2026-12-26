// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Quote, QuoteSource, QuotePolicy} from "../contracts/QuotePolicy.sol";

contract FixedFeed is QuoteSource {
    error Unavailable();
    Quote private sample;
    bool private available;
    address private immutable editor = msg.sender;

    function set(Quote memory next, bool online) external {
        require(msg.sender == editor);
        (sample, available) = (next, online);
    }

    function quote() external view returns (Quote memory) {
        if (!available) revert Unavailable();
        return sample;
    }
}

contract ObserveOraclePolicy {
    bytes32 private constant BASE = "BASE";
    bytes32 private constant USD = "USD";
    bytes32 private constant OTHER = "OTHER";
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        FixedFeed primary = new FixedFeed();
        FixedFeed backup = new FixedFeed();
        QuotePolicy policy = new QuotePolicy(primary, backup, BASE, USD, 10);
        primary.set(Quote(BASE, USD, 12_345, 3, 10), true);
        backup.set(Quote(BASE, USD, 123_4500, 5, 15), true);
        (uint256 value, bool fallbackUsed) = policy.value(51, 20);
        emit Observation(1, value, 629, 0, 0);
        emit Observation(2, fallbackUsed ? 1 : 0, 0, 0, 0);

        (value, fallbackUsed) = policy.value(51, 21);
        emit Observation(3, value, 629, 0, 0);
        emit Observation(4, fallbackUsed ? 1 : 0, 1, 0, 0);

        primary.set(Quote(BASE, OTHER, 100, 0, 20), true);
        (, fallbackUsed) = policy.value(51, 21);
        emit Observation(5, fallbackUsed ? 1 : 0, 1, 0, 0);
        primary.set(Quote(OTHER, USD, 100, 0, 20), true);
        (, fallbackUsed) = policy.value(51, 21);
        emit Observation(6, fallbackUsed ? 1 : 0, 1, 0, 0);
        primary.set(Quote(BASE, USD, 100, 13, 20), true);
        (, fallbackUsed) = policy.value(51, 21);
        emit Observation(7, fallbackUsed ? 1 : 0, 1, 0, 0);
        primary.set(Quote(BASE, USD, 100, 0, 22), true);
        (, fallbackUsed) = policy.value(51, 21);
        emit Observation(8, fallbackUsed ? 1 : 0, 1, 0, 0);

        primary.set(Quote(BASE, USD, 100, 0, 20), false);
        (value, fallbackUsed) = policy.value(51, 21);
        emit Observation(9, value, 629, 0, 0);
        emit Observation(10, fallbackUsed ? 1 : 0, 1, 0, 0);
        backup.set(Quote(BASE, OTHER, 100, 0, 20), true);
        (bool assigned, bytes memory reason) = address(policy).staticcall(abi.encodeCall(policy.value, (51, 21)));
        emit Observation(11, !assigned && bytes4(reason) == QuotePolicy.NoAdmissibleQuote.selector ? 1 : 0, 1, 0, 0);
    }
}
