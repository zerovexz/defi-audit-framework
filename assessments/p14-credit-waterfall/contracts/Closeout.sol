// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Closeout {
    address public immutable operator = msg.sender;
    uint64 public immutable debt;
    uint64 public immutable collateral;
    uint64 public reserve;
    bool public closed;
    uint64 public borrowerCredit;
    uint64 public uncovered;

    constructor(uint64 debtUnits, uint64 collateralUnits, uint64 reserveUnits) {
        require(debtUnits > 0);
        debt = debtUnits;
        collateral = collateralUnits;
        reserve = reserveUnits;
    }

    // Controlled accounting snapshot. The approved price is supplied in integer cents per unit.
    function settle(uint64 approvedPriceCents) external {
        require(msg.sender == operator && !closed && approvedPriceCents > 0);
        uint256 gross = uint256(collateral) * approvedPriceCents / 100;
        require(gross <= type(uint64).max);
        uint64 proceeds = uint64(gross);
        closed = true;
        if (proceeds > debt) {
            borrowerCredit = proceeds - debt;
        } else {
            uint64 missing = debt - proceeds;
            uint64 insured = missing < reserve ? missing : reserve;
            reserve -= insured;
            uncovered = missing - insured;
        }
    }
}
