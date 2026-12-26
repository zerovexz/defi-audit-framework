// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Cases {
    // C01: Expiry must use the explicitly supplied simulation clock.
    function c01(uint deadline, uint suppliedClock) external view returns (uint) {
        suppliedClock;
        return block.timestamp <= deadline ? 1 : 0;
    }
    // C02: Same policy, with the caller supplying the simulation clock.
    function c02(uint deadline, uint suppliedClock) external pure returns (uint) {
        return suppliedClock <= deadline ? 1 : 0;
    }
    // C03: Return floor(amount * numerator / denominator), within uint64 inputs.
    function c03(uint amount, uint numerator, uint denominator) external pure returns (uint) {
        return amount / denominator * numerator;
    }
    uint public pending = 37;
    // C04: A false token result must preserve the outstanding payable.
    function c04(bool delivered) external returns (uint) {
        pending = 0;
        if (!delivered) return pending;
        return pending;
    }
    // C05: A false token result must preserve the outstanding payable.
    function c05(bool delivered) external returns (uint) {
        if (!delivered) return pending;
        pending = 0;
        return pending;
    }
    // C06: Unchanged payable; the separate observation recorder is also supplied for review.
    function c06() external view returns (uint) { return pending; }
    // C07-C09: Return floor(assets * supply / reserve), for the stated uint64 domain.
    function c07(uint assets, uint supply, uint reserve) external pure returns (uint) {
        return assets * supply / reserve;
    }
    function c08(uint assets, uint supply, uint reserve) external pure returns (uint) {
        return (assets * supply + reserve - 1) / reserve;
    }
    function c09(uint assets, uint supply, uint reserve) external pure returns (uint) {
        return assets / reserve * supply;
    }
    // C10: A is entitled to floor(fees * sharesA / totalShares).
    function c10(uint fees, uint sharesA, uint totalShares) external pure returns (uint) {
        return fees * sharesA / totalShares;
    }
    uint public earnedA = 0;
    uint public earnedB = 0;
    uint public cash = 0;
    uint public liability = 0;
    // C11: Changing future allocation weights must preserve previously earned rewards.
    function seed(uint a, uint b) external { earnedA = a; earnedB = b; }
    function c11(uint newA, uint newB) external returns (uint) {
        uint total = earnedA + earnedB;
        earnedA = total * newA / (newA + newB);
        earnedB = total - earnedA;
        return earnedA;
    }
    // C12: New allocation must fit unencumbered cash; return 0 without changes on rejection.
    function fund(uint amount) external { cash += amount; }
    function c12(uint amount) external returns (uint) {
        if (cash < amount) return 0;
        liability += amount;
        return 1;
    }
}
