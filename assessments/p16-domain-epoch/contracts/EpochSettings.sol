// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract EpochSettings {
    bytes32 private constant DOMAIN_TYPE =
        keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)");
    bytes32 private constant UPDATE_TYPE = keccak256("Update(uint64 epoch,uint64 nonce,uint64 setting)");
    bytes32 private constant NAME = keccak256("Local Settings Fixture");
    bytes32 private constant VERSION = keccak256("1");
    uint256 private constant MAX_CANONICAL_S =
        0x7fffffffffffffffffffffffffffffff5d576e7357a4501ddfe92f46681b20a0;

    error InvalidAuthorization();

    address public immutable operator = msg.sender;
    address public signer;
    uint64 public epoch = 1;
    uint64 public nextNonce;
    uint64 public setting;

    constructor(address initialSigner) {
        require(initialSigner != address(0));
        signer = initialSigner;
    }

    function rotate(address replacement) external {
        require(msg.sender == operator && replacement != address(0) && replacement != signer);
        signer = replacement;
        ++epoch;
        nextNonce = 0;
    }

    function update(uint64 approvedEpoch, uint64 nonce, uint64 nextSetting, uint8 v, bytes32 r, bytes32 s) external {
        if (approvedEpoch != epoch || nonce != nextNonce || nextSetting > 100 || uint256(s) > MAX_CANONICAL_S) {
            revert InvalidAuthorization();
        }
        bytes32 domain = keccak256(abi.encode(DOMAIN_TYPE, NAME, VERSION, block.chainid, address(this)));
        bytes32 content = keccak256(abi.encode(UPDATE_TYPE, approvedEpoch, nonce, nextSetting));
        bytes32 digest = keccak256(abi.encodePacked(hex"1901", domain, content));
        if (ecrecover(digest, v, r, s) != signer) revert InvalidAuthorization();
        nextNonce = nonce + 1;
        setting = nextSetting;
    }
}
