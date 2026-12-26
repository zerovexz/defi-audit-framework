// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

contract EpochRewards {
    address public owner;
    address public immutable participantA;
    address public immutable participantB;

    uint public cash;
    uint public liability;
    uint public weightA;
    uint public weightB;
    uint public accruedA;
    uint public accruedB;
    uint public paidA;
    uint public paidB;
    uint public epoch;

    modifier onlyOwner() {
        _checkOwner();
        _;
    }

    constructor(address a, address b, uint wa, uint wb) {
        require(a != address(0) && b != address(0) && a != b, "invalid participants");
        _validateWeights(wa, wb);

        owner = msg.sender;
        participantA = a;
        participantB = b;
        weightA = wa;
        weightB = wb;
    }

    function fund(uint amount) external onlyOwner {
        cash += amount;
    }

    function allocate(uint amount) external onlyOwner {
        require(cash >= liability + amount, "insufficient cash");

        uint totalWeight = weightA + weightB;
        uint shareA = _portion(amount, weightA, totalWeight);
        uint shareB = amount - shareA;

        accruedA += shareA;
        accruedB += shareB;
        liability += amount;
        epoch += 1;
    }

    function reweight(uint wa, uint wb) public virtual onlyOwner {
        _setWeights(wa, wb);
    }

    function claim() external returns (uint amount) {
        if (msg.sender == participantA) {
            amount = accruedA;
            require(amount != 0, "nothing to claim");
            accruedA = 0;
            paidA += amount;
        } else if (msg.sender == participantB) {
            amount = accruedB;
            require(amount != 0, "nothing to claim");
            accruedB = 0;
            paidB += amount;
        } else {
            revert("not a participant");
        }

        liability -= amount;
        cash -= amount;
    }

    function _checkOwner() internal view {
        require(msg.sender == owner, "not owner");
    }

    function _setWeights(uint wa, uint wb) internal {
        _validateWeights(wa, wb);
        weightA = wa;
        weightB = wb;
    }

    function _validateWeights(uint wa, uint wb) internal pure {
        require(wa > 0 && wb > 0 && wa + wb <= 100, "invalid weights");
    }

    function _portion(uint amount, uint numerator, uint denominator)
        internal
        pure
        returns (uint)
    {
        return (amount / denominator) * numerator
            + ((amount % denominator) * numerator) / denominator;
    }
}

contract EpochRewardsOpposed is EpochRewards {
    constructor(address a, address b, uint wa, uint wb)
        EpochRewards(a, b, wa, wb)
    {}

    function reweight(uint wa, uint wb) public override onlyOwner {
        _validateWeights(wa, wb);

        uint outstanding = accruedA + accruedB;
        uint totalWeight = wa + wb;
        accruedA = _portion(outstanding, wa, totalWeight);
        accruedB = outstanding - accruedA;
        weightA = wa;
        weightB = wb;
    }
}
