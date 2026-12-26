// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {LocalFeed, LocalOracle, LocalCredit, LocalCover, LocalBacking} from "../contracts/Market.sol";

contract FixtureFeed is LocalFeed {
    int256 private value;
    uint8 private decimals;
    uint64 private updated;
    bool private confident;
    bool private failed;

    function record(int256 v, uint8 d, uint64 t, bool confidence, bool unavailable) external {
        (value, decimals, updated, confident, failed) = (v, d, t, confidence, unavailable);
    }

    function latest() external view returns (int256, uint8, uint64, bool) {
        require(!failed);
        return (value, decimals, updated, confident);
    }
}

contract ObserveMarket {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        FixtureFeed source = new FixtureFeed();
        FixtureFeed backup = new FixtureFeed();
        LocalOracle oracle = new LocalOracle(source, backup, 20);
        LocalCredit credit = new LocalCredit(oracle);
        LocalCover cover = new LocalCover(oracle);
        source.record(300e8, 8, 80, true, false);
        backup.record(250e6, 6, 96, true, false);
        emit Observation(1, oracle.quote(100, true), 300, 1_000_000, 1);
        emit Observation(2, credit.creditLimit(2, 100), 600_000_000, 60, 100);
        emit Observation(3, cover.mark(2, 100), 300_000_000, 2, 1);
        emit Observation(4, oracle.quote(101, true), 250, 1_000_000, 1);
        source.record(-1, 8, 101, true, false);
        emit Observation(5, oracle.quote(101, true), 250, 1_000_000, 1);
        source.record(300e8, 8, 102, true, true);
        emit Observation(6, oracle.quote(102, true), 250, 1_000_000, 1);
        (bool unavailable,) = address(oracle).staticcall(abi.encodeCall(oracle.quote, (102, false)));
        emit Observation(7, unavailable ? 1 : 0, 0, 0, 0);
        backup.record(250e6, 6, 104, false, false);
        (bool lowConfidence,) = address(oracle).staticcall(abi.encodeCall(oracle.quote, (104, true)));
        emit Observation(8, lowConfidence ? 1 : 0, 0, 0, 0);
        (uint64 paid, uint64 remaining) = credit.closeDebt(120, 35);
        emit Observation(9, remaining, 120, 35, 0);
        emit Observation(10, paid + remaining, 120, 0, 0);
        emit Observation(11, uint256(cover.margin(100, -15, 5)), 100, 20, 0);
        LocalBacking backing = new LocalBacking();
        backing.book(105, 100);
        backing.redeem(20);
        emit Observation(12, backing.supply(), 100, 20, 0);
        emit Observation(13, backing.reserve(), 105, 20, 0);
        (bool deficit,) = address(backing).call(abi.encodeCall(backing.book, (9, 10)));
        emit Observation(14, deficit ? 1 : 0, 0, 0, 0);
    }
}
