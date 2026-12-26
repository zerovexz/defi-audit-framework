// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ReviewLedger, ReviewLedgerV2, LocalSigner, ReviewedReceipt} from "../contracts/ReviewLedger.sol";
import {ERC1967Proxy} from "../contracts/proxy/ERC1967/ERC1967Proxy.sol";

interface FixtureKey {
    function addr(uint256 key) external returns (address);
    function sign(uint256 key, bytes32 digest) external returns (uint8, bytes32, bytes32);
    function warp(uint256 time) external;
}

contract OrdinaryActor {
    function attempt(address target, bytes calldata data) external returns (bool) {
        (bool success,) = target.call(data);
        return success;
    }
}

contract ObserveAuthorization {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);
    FixtureKey private constant VM = FixtureKey(address(uint160(uint256(keccak256("hevm cheat code")))));
    uint256 private constant FIXTURE_KEY = 42;

    function test_RecordObservations() external {
        inspectUpgrade();
        inspectSignatures();
    }

    function inspectUpgrade() private {
        ReviewLedger v1 = new ReviewLedger();
        ReviewLedgerV2 v2 = new ReviewLedgerV2();
        bytes memory init = abi.encodeCall(v1.initialize, (address(this), 100));
        (bool direct,) = address(v1).call(init);
        emit Observation(1, direct ? 1 : 0, 0, 0, 0);
        ReviewLedger proxy = ReviewLedger(address(new ERC1967Proxy(address(v1), init)));
        (bool repeated,) = address(proxy).call(init);
        emit Observation(2, repeated ? 1 : 0, 0, 0, 0);
        proxy.book(13);
        OrdinaryActor other = new OrdinaryActor();
        emit Observation(3, other.attempt(address(proxy), abi.encodeCall(proxy.book, (5))) ? 1 : 0, 0, 0, 0);
        bytes memory upgrade = abi.encodeCall(proxy.upgradeToAndCall, (address(v2), abi.encodeCall(v2.migrate, ())));
        emit Observation(4, other.attempt(address(proxy), upgrade) ? 1 : 0, 0, 0, 0);
        proxy.upgradeToAndCall(address(v2), abi.encodeCall(v2.migrate, ()));
        ReviewLedgerV2 upgraded = ReviewLedgerV2(address(proxy));
        emit Observation(5, upgraded.openingBalance(), 100, 0, 0);
        emit Observation(6, upgraded.booked(), 13, 0, 0);
        emit Observation(7, upgraded.migratedTotal(), 100, 13, 0);
        (bool secondMigration,) = address(upgraded).call(abi.encodeCall(upgraded.migrate, ()));
        emit Observation(8, secondMigration ? 1 : 0, 0, 0, 0);
    }

    function sign(ReviewedReceipt receipt, uint256 units, uint256 count, uint256 expires)
        private returns (bytes memory)
    {
        (uint8 v, bytes32 r, bytes32 s) = VM.sign(FIXTURE_KEY, receipt.typedDigest(units, count, expires));
        return abi.encodePacked(r, s, v);
    }

    function inspectSignatures() private {
        VM.warp(100);
        LocalSigner signer = new LocalSigner(VM.addr(FIXTURE_KEY));
        ReviewedReceipt receipt = new ReviewedReceipt(signer);
        ReviewedReceipt wrongDomain = new ReviewedReceipt(signer);
        bytes memory valid = sign(receipt, 9, 0, 100);
        bytes memory callData = abi.encodeCall(receipt.accept, (9, 0, 100, valid));
        (bool crossDomain,) = address(wrongDomain).call(callData);
        emit Observation(9, crossDomain ? 1 : 0, 0, 0, 0);
        receipt.accept(9, 0, 100, valid);
        emit Observation(10, receipt.total(), 9, 0, 0);
        (bool reused,) = address(receipt).call(callData);
        emit Observation(11, reused ? 1 : 0, 0, 0, 0);
        bytes memory expired = sign(receipt, 5, 1, 100);
        VM.warp(101);
        (bool late,) = address(receipt).call(abi.encodeCall(receipt.accept, (5, 1, 100, expired)));
        emit Observation(12, late ? 1 : 0, 0, 0, 0);
        emit Observation(13, receipt.nonce(), 1, 0, 0);
    }
}
