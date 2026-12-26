// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {EpochSettings} from "../contracts/EpochSettings.sol";

interface LocalSign {
    function addr(uint256 fixtureKey) external returns (address);
    function sign(uint256 fixtureKey, bytes32 digest) external returns (uint8, bytes32, bytes32);
}

contract UnprivilegedRole {
    function request(EpochSettings settings, address replacement) external returns (bool ok) {
        (ok,) = address(settings).call(abi.encodeCall(settings.rotate, (replacement)));
    }
}

contract ObserveEpoch {
    LocalSign private constant VM = LocalSign(address(uint160(uint256(keccak256("hevm cheat code")))));
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        address first = VM.addr(31);
        address second = VM.addr(37);
        EpochSettings settings = new EpochSettings(first);
        emit Observation(1, submit(settings, 31, 1, 0, 12) ? 1 : 0, 1, 0, 0);
        emit Observation(2, submit(settings, 31, 1, 0, 12) ? 1 : 0, 0, 0, 0);
        emit Observation(3, new UnprivilegedRole().request(settings, second) ? 1 : 0, 0, 0, 0);
        settings.rotate(second);
        emit Observation(4, settings.epoch(), 2, 0, 0);
        emit Observation(5, submit(settings, 37, 1, 0, 24) ? 1 : 0, 0, 0, 0);
        emit Observation(6, submit(settings, 31, 2, 0, 24) ? 1 : 0, 0, 0, 0);
        emit Observation(7, settings.nextNonce(), 0, 0, 0);
        emit Observation(8, settings.setting(), 12, 0, 0);
        emit Observation(9, submit(settings, 37, 2, 0, 24) ? 1 : 0, 1, 0, 0);
        emit Observation(10, settings.setting(), 24, 0, 0);
    }

    function submit(EpochSettings settings, uint256 fixtureKey, uint64 epoch, uint64 nonce, uint64 value)
        private returns (bool ok)
    {
        bytes32 domain = keccak256(abi.encode(
            keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"),
            keccak256(bytes("Local Settings Fixture")), keccak256(bytes("1")), block.chainid, address(settings)
        ));
        bytes32 data = keccak256(abi.encode(keccak256("Update(uint64 epoch,uint64 nonce,uint64 setting)"), epoch, nonce, value));
        (uint8 v, bytes32 r, bytes32 s) = VM.sign(fixtureKey, keccak256(bytes.concat(hex"1901", domain, data)));
        (ok,) = address(settings).call(abi.encodeCall(settings.update, (epoch, nonce, value, v, r, s)));
    }
}
