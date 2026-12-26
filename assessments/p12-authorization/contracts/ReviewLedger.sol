// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Initializable} from "./proxy/utils/Initializable.sol";
import {UUPSUpgradeable} from "./proxy/utils/UUPSUpgradeable.sol";
import {ECDSA} from "./utils/cryptography/ECDSA.sol";
import {MessageHashUtils} from "./utils/cryptography/MessageHashUtils.sol";
import {IERC1271} from "./interfaces/IERC1271.sol";

contract ReviewLedger is Initializable, UUPSUpgradeable {
    address public operator;
    uint128 public openingBalance;
    uint128 public booked;

    constructor() {
        _disableInitializers();
    }

    modifier onlyOperator() {
        require(msg.sender == operator);
        _;
    }

    function initialize(address owner, uint128 opening) external initializer {
        require(owner != address(0));
        operator = owner;
        openingBalance = opening;
    }

    function book(uint128 amount) external onlyOperator {
        booked += amount;
    }

    function _authorizeUpgrade(address) internal override onlyOperator {}
}

contract ReviewLedgerV2 is ReviewLedger {
    uint256 public migratedTotal;

    function migrate() external onlyOperator reinitializer(2) {
        migratedTotal = uint256(openingBalance) + booked;
    }
}

contract LocalSigner is IERC1271 {
    address private immutable delegate;

    constructor(address approved) {
        delegate = approved;
    }

    function isValidSignature(bytes32 digest, bytes memory signature) external view returns (bytes4) {
        (address recovered, ECDSA.RecoverError error,) = ECDSA.tryRecover(digest, signature);
        return error == ECDSA.RecoverError.NoError && recovered == delegate
            ? IERC1271.isValidSignature.selector
            : bytes4(0xffffffff);
    }
}

contract ReviewedReceipt {
    bytes32 private constant DOMAIN_TYPE =
        keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)");
    bytes32 private constant RECEIPT_TYPE = keccak256("Receipt(uint256 units,uint256 nonce,uint256 expires)");
    IERC1271 public immutable signer;
    uint256 public nonce;
    uint256 public total;

    constructor(IERC1271 approved) {
        signer = approved;
    }

    function typedDigest(uint256 units, uint256 count, uint256 expires) public view returns (bytes32) {
        bytes32 domain = keccak256(abi.encode(
            DOMAIN_TYPE, keccak256("LocalReceipt"), keccak256("1"), block.chainid, address(this)
        ));
        return MessageHashUtils.toTypedDataHash(domain, keccak256(abi.encode(RECEIPT_TYPE, units, count, expires)));
    }

    function accept(uint256 units, uint256 count, uint256 expires, bytes calldata signature) external {
        require(count == nonce && block.timestamp <= expires);
        require(signer.isValidSignature(typedDigest(units, count, expires), signature)
            == IERC1271.isValidSignature.selector);
        ++nonce;
        total += units;
    }
}
