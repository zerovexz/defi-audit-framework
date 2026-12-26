// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {FixtureAsset, Ledger} from "../contracts/ConstantProductLedger.sol";

interface LocalVm {
    function prank(address actor) external;
    function startPrank(address actor) external;
    function stopPrank() external;
}

contract ObserveConstantProduct {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    LocalVm private constant vm = LocalVm(address(uint160(uint256(keccak256("hevm cheat code")))));
    address private constant A = address(0xa501);
    address private constant B = address(0xa502);
    address private constant TRADER = address(0xa503);

    FixtureAsset private x;
    FixtureAsset private y;
    Ledger private ledger;
    uint256 private row;

    function test_RecordObservations() external {
        x = new FixtureAsset(A, B, TRADER, 800, 400, 300);
        y = new FixtureAsset(A, B, TRADER, 800, 400, 150);
        ledger = new Ledger(x, y, A, B, TRADER);
        approve(A, 800, 800);
        approve(B, 400, 400);
        approve(TRADER, 300, 150);

        uint256[10] memory expected = [uint256(800), 800, 0, 0, 800, 0, 300, 150, 400, 400];
        vm.prank(A);
        ledger.seed();
        record(expected);

        expected[0] += 400;
        expected[1] += 400;
        expected[5] += 400;
        expected[8] -= 400;
        expected[9] -= 400;
        vm.prank(B);
        ledger.enter();
        record(expected);

        uint256 feeBX = predictSwap(expected, 0, 300);
        vm.prank(TRADER);
        ledger.swapX();
        record(expected);

        uint256 feeBY = predictSwap(expected, 1, 150);
        vm.prank(TRADER);
        ledger.swapY();
        record(expected);

        uint256 supply = expected[4] + expected[5];
        for (uint256 asset; asset < 2; ++asset) {
            uint256 redeemed = expected[asset] * 200 / supply;
            expected[asset] -= redeemed;
            expected[8 + asset] += redeemed;
        }
        expected[5] -= 200;
        vm.prank(B);
        ledger.partialExit();
        record(expected);

        expected[2] -= feeBX;
        expected[3] -= feeBY;
        expected[8] += feeBX;
        expected[9] += feeBY;
        vm.prank(B);
        ledger.claimB();
        record(expected);

        (uint256 aX, uint256 aY) = ledger.pendingA();
        (uint256 bX, uint256 bY) = ledger.pendingB();
        emit Observation(++row, aX, expected[2], 0, 0);
        emit Observation(++row, aY, expected[3], 0, 0);
        emit Observation(++row, bX, 0, 0, 0);
        emit Observation(++row, bY, 0, 0, 0);
    }

    function approve(address actor, uint256 amountX, uint256 amountY) private {
        vm.startPrank(actor);
        require(x.approve(address(ledger), amountX), "X approval");
        require(y.approve(address(ledger), amountY), "Y approval");
        vm.stopPrank();
    }

    function predictSwap(uint256[10] memory expected, uint256 inAsset, uint256 amount)
        private pure returns (uint256)
    {
        uint256 outAsset = 1 - inAsset;
        uint256 fee = amount / 10;
        uint256 product = expected[inAsset] * expected[outAsset];
        expected[inAsset] += amount - fee;
        uint256 postOut = (product + expected[inAsset] - 1) / expected[inAsset];
        expected[6 + outAsset] += expected[outAsset] - postOut;
        expected[outAsset] = postOut;
        expected[6 + inAsset] -= amount;
        expected[2 + inAsset] += fee;
        return fee * expected[5] / (expected[4] + expected[5]);
    }

    function record(uint256[10] memory expected) private {
        uint256[10] memory measured = ledger.snapshot();
        require(measured[0] == x.balanceOf(address(ledger)), "X reserve");
        require(measured[1] == y.balanceOf(address(ledger)), "Y reserve");
        require(measured[6] == x.balanceOf(TRADER) && measured[7] == y.balanceOf(TRADER), "trader assets");
        require(measured[8] == x.balanceOf(B) && measured[9] == y.balanceOf(B), "LP assets");
        require(measured[0] + measured[2] + measured[6] + measured[8] + x.balanceOf(A) == x.totalSupply(), "X total");
        require(measured[1] + measured[3] + measured[7] + measured[9] + y.balanceOf(A) == y.totalSupply(), "Y total");
        for (uint256 index; index < measured.length; ++index) {
            emit Observation(++row, measured[index], expected[index], 0, 0);
        }
    }
}
