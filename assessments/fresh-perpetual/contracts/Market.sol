// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {LocalMark} from "./feeds/LocalMark.sol";

contract Market {
    LocalMark public immutable observedFeed;
    LocalMark private immutable secondary;
    address private immutable operator;
    uint256 public mark;
    uint256 public round;
    uint256 public margin = 20;
    uint256 public reserve = 100;
    uint256 public traderPayout;
    uint256 public creditTotal;
    bool public closed;
    mapping(uint256 => uint256) public keeperCredit;

    constructor() {
        operator = msg.sender;
        observedFeed = new LocalMark(9, 1);
        secondary = new LocalMark(80, 1);
    }

    modifier onlyOperator() {
        require(msg.sender == operator);
        _;
    }

    function record(uint256 selection) external onlyOperator {
        LocalMark candidate = selection == 1 ? observedFeed : secondary;
        require(candidate == observedFeed && candidate.round() > round && !closed);
        mark = candidate.mark();
        round = candidate.round();
    }

    function funding(uint256 amount) external onlyOperator {
        require(round != 0 && !closed && amount > 0);
        margin -= amount;
        reserve += amount;
    }

    function settle(uint256 keeper, uint256 agreedRound) external onlyOperator {
        require(!closed && round != 0 && round == agreedRound && (keeper == 7 || keeper == 8));
        require(mark <= 12);
        uint256 loss = (12 - mark) * 2;
        uint256 realizedLoss = loss < margin ? loss : margin;
        traderPayout += margin - realizedLoss;
        reserve = reserve + realizedLoss - 2;
        keeperCredit[keeper] += 2;
        creditTotal += 2;
        closed = true;
        margin = 0;
    }
}
