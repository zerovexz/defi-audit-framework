// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract LocalEscrow {
    bytes32 public immutable lane;
    bytes32 public immutable asset;
    uint64 public escrow;
    uint32 public issued;
    mapping(uint32 => bytes32) private commitments;
    address public immutable operator = msg.sender;

    constructor(bytes32 sourceLane, bytes32 assetId) {
        lane = sourceLane;
        asset = assetId;
    }

    function deposit(uint32 units) external returns (uint32 receipt) {
        require(msg.sender == operator && units != 0);
        escrow += units;
        receipt = ++issued;
        commitments[receipt] = keccak256(abi.encode(lane, asset, receipt, units));
    }

    function commitment(uint32 receipt) external view returns (bytes32) {
        return commitments[receipt];
    }
}

contract LocalDestination {
    LocalEscrow public immutable source;
    uint32 public nextReceipt = 1;
    uint64 public supply;
    address public immutable reviewer = msg.sender;

    constructor(LocalEscrow approvedSource) {
        source = approvedSource;
    }

    function settle(bytes32 lane, bytes32 asset, uint32 receipt, uint32 units, bool finalized) external {
        require(msg.sender == reviewer && finalized && receipt == nextReceipt && units != 0);
        require(lane == source.lane() && asset == source.asset());
        require(keccak256(abi.encode(lane, asset, receipt, units)) == source.commitment(receipt));
        uint64 next = supply + units;
        require(next <= source.escrow());
        supply = next;
        ++nextReceipt;
    }
}
