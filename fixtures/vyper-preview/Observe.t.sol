// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

interface SharePreview {
    function preview_deposit(uint256 assets, uint256 supply, uint256 managed) external view returns (uint256);
}

contract ObserveVyperPreview {
    SharePreview private immutable preview;

    constructor() {
        bytes memory creation = hex"APPROVED_VYPER_CREATION";
        address deployed;
        assembly ("memory-safe") {
            deployed := create(0, add(creation, 32), mload(creation))
        }
        require(deployed.code.length > 0);
        preview = SharePreview(deployed);
    }

    function test_InitializedNonempty() external view {
        require(preview.preview_deposit(17, 0, 0) == 17);
    }

    function test_ExactShares() external view {
        require(preview.preview_deposit(12, 20, 40) == 6);
    }

    function test_FractionRoundsDown() external view {
        require(preview.preview_deposit(11, 12, 7) == 18);
    }

    function test_EmptyAssetBalanceRejected() external view {
        (bool success,) = address(preview).staticcall(abi.encodeCall(preview.preview_deposit, (11, 12, 0)));
        require(!success);
    }

    function test_UnrepresentedBackingRejected() external view {
        (bool success,) = address(preview).staticcall(abi.encodeCall(preview.preview_deposit, (11, 0, 7)));
        require(!success);
    }

    function test_AssetInputWidthRejected() external view {
        (bool success,) = address(preview).staticcall(abi.encodeCall(preview.preview_deposit, (2**128, 12, 7)));
        require(!success);
    }
}
