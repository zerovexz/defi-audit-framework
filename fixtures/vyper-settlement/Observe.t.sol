// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

interface Custody {
    function appoint(address) external;
    function add_funding(uint256) external;
    function available() external view returns (uint256);
    function paid(address) external view returns (uint256);
}

interface Settlement {
    function queue(address, uint256) external;
    function settle() external;
    function pending(address) external view returns (uint256);
}

contract LocalClaimant {
    function settle(Settlement target) external returns (uint256) {
        (bool success,) = address(target).call(abi.encodeCall(target.settle, ()));
        return success ? 1 : 0;
    }
}

contract ObserveVyperSettlement {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);
    uint256 private row;

    function test_RecordObservations() external {
        Custody custody = Custody(deploy(hex"APPROVED_CUSTODY_CREATION"));
        Settlement settlement = Settlement(deploy(bytes.concat(hex"APPROVED_SETTLEMENT_CREATION", abi.encode(custody))));
        custody.appoint(address(settlement));
        LocalClaimant first = new LocalClaimant();
        LocalClaimant second = new LocalClaimant();
        settlement.queue(address(first), 70);
        settlement.queue(address(second), 65);
        record(custody.available());
        record(settlement.pending(address(first)));
        record(settlement.pending(address(second)));
        record(first.settle(settlement));
        record(custody.available());
        record(custody.paid(address(first)));
        record(settlement.pending(address(first)));
        record(second.settle(settlement));
        record(custody.available());
        record(custody.paid(address(second)));
        record(settlement.pending(address(second)));
        custody.add_funding(30);
        record(custody.available());
        record(second.settle(settlement));
        record(custody.available());
        record(custody.paid(address(second)));
        record(settlement.pending(address(second)));
        record(second.settle(settlement));
        record(custody.available());
        record(custody.paid(address(first)) + custody.paid(address(second)) + custody.available());
    }

    function deploy(bytes memory code) private returns (address target) {
        assembly ("memory-safe") { target := create(0, add(code, 32), mload(code)) }
        require(target != address(0));
    }

    function record(uint256 value) private {
        emit Observation(++row, value, 0, 0, 0);
    }
}
