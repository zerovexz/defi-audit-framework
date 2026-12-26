// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract CorrectAccounting {
    function verify(uint16 reserve, uint16 issued) external pure {
        require(issued <= reserve);
        uint256 available = uint256(reserve) - issued;
        assert(available + issued == reserve);
    }
}

contract IncorrectAccounting {
    function verify(uint16 reserve, uint16 issued) external pure {
        require(issued <= reserve);
        uint256 available = uint256(reserve) - issued;
        assert(available + issued + 1 == reserve);
    }
}
