// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

interface VM {
    function etch(address account, bytes calldata code) external;
    function store(address account, bytes32 slot, bytes32 value) external;
    function load(address account, bytes32 slot) external view returns (bytes32);
}

contract StateObserver {
    VM private constant vm = VM(address(uint160(uint256(keccak256("hevm cheat code")))));
    address private constant ledger = address(0xcafe);

    event Outcome(bool accepted, bytes data, uint256 journal, uint256 neighbor);

    function testObserveAccepted() public {
        observe(hex"600760005560005460005260206000f3");
    }

    function testObserveRejected() public {
        observe(hex"600760005560006000fd");
    }

    function observe(bytes memory runtime) private {
        vm.etch(ledger, runtime);
        vm.store(ledger, bytes32(uint256(0)), bytes32(uint256(5)));
        vm.store(ledger, bytes32(uint256(1)), bytes32(uint256(9)));
        (bool accepted, bytes memory data) = ledger.call{gas: 300000}("");
        emit Outcome(accepted, data, uint256(vm.load(ledger, bytes32(uint256(0)))),
                     uint256(vm.load(ledger, bytes32(uint256(1)))));
    }
}
