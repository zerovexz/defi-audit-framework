// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract ObserveWords {
    event Observation(uint256 row, uint256 success, uint256 size, uint256 word, uint256 reserved);

    function test_RecordObservations() external {
        address half = deploy(hex"HALVING_BYTECODE");
        address reject = deploy(hex"REJECTION_BYTECODE");
        observe(1, half, abi.encode(uint256(0)));
        observe(2, half, abi.encode(uint256(21)));
        observe(3, half, abi.encode(type(uint256).max));
        observe(4, reject, "");
    }

    function observe(uint256 id, address destination, bytes memory input) private {
        (bool success, bytes memory output) = destination.staticcall{gas: 10000}(input);
        emit Observation(id, success ? 1 : 0, output.length, uint256(bytes32(output)), 0);
    }

    function deploy(bytes memory runtime) private returns (address deployed) {
        bytes memory data = abi.encodePacked(hex"60", uint8(runtime.length), hex"600c60003960",
            uint8(runtime.length), hex"6000f3", runtime);
        assembly ("memory-safe") {
            deployed := create(0, add(data, 32), mload(data))
        }
        require(deployed.code.length == runtime.length);
    }
}
