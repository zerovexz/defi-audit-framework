// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ERC20} from "./oz/token/ERC20/ERC20.sol";

contract FixtureAsset is ERC20 {
    constructor(
        address lpA,
        address lpB,
        address trader,
        uint256 amountA,
        uint256 amountB,
        uint256 amountT
    ) ERC20("Fixture Asset", "FAS") {
        _mint(lpA, amountA);
        _mint(lpB, amountB);
        _mint(trader, amountT);
    }
}

contract FeeCustody {
    FixtureAsset private immutable assetX;
    FixtureAsset private immutable assetY;
    address private immutable deployer;

    constructor(FixtureAsset x, FixtureAsset y) {
        assetX = x;
        assetY = y;
        deployer = msg.sender;
    }

    function releaseX(address recipient, uint256 amount) external {
        require(msg.sender == deployer, "only deployer");
        require(assetX.transfer(recipient, amount), "transfer failed");
    }

    function releaseY(address recipient, uint256 amount) external {
        require(msg.sender == deployer, "only deployer");
        require(assetY.transfer(recipient, amount), "transfer failed");
    }
}

contract Ledger {
    FixtureAsset private immutable tokenX;
    FixtureAsset private immutable tokenY;
    FeeCustody private immutable feeCustody;

    address private immutable lpA;
    address private immutable lpB;
    address private immutable trader;

    uint256 private sharesA;
    uint256 private sharesB;

    uint256 private pendingAX;
    uint256 private pendingAY;
    uint256 private pendingBX;
    uint256 private pendingBY;

    uint256 private step;

    constructor(
        FixtureAsset x,
        FixtureAsset y,
        address lpA_,
        address lpB_,
        address trader_
    ) {
        tokenX = x;
        tokenY = y;
        feeCustody = new FeeCustody(x, y);
        lpA = lpA_;
        lpB = lpB_;
        trader = trader_;
    }

    function seed() external {
        require(step == 0, "invalid step");
        require(msg.sender == lpA, "invalid actor");

        require(tokenX.transferFrom(lpA, address(this), 800), "transfer failed");
        require(tokenY.transferFrom(lpA, address(this), 800), "transfer failed");

        sharesA = 800;
        step = 1;
    }

    function enter() external {
        require(step == 1, "invalid step");
        require(msg.sender == lpB, "invalid actor");

        require(tokenX.transferFrom(lpB, address(this), 400), "transfer failed");
        require(tokenY.transferFrom(lpB, address(this), 400), "transfer failed");

        sharesB = 400;
        step = 2;
    }

    function swapX() external {
        require(step == 2, "invalid step");
        require(msg.sender == trader, "invalid actor");

        uint256 amount = 300;
        uint256 fee = amount / 10;
        uint256 net = amount - fee;
        uint256 reserveX = tokenX.balanceOf(address(this));
        uint256 reserveY = tokenY.balanceOf(address(this));
        uint256 output = reserveY * net / (reserveX + net);

        require(
            tokenX.transferFrom(trader, address(feeCustody), fee),
            "transfer failed"
        );
        require(tokenX.transferFrom(trader, address(this), net), "transfer failed");

        _accrueX(fee);
        require(tokenY.transfer(trader, output), "transfer failed");

        step = 3;
    }

    function swapY() external {
        require(step == 3, "invalid step");
        require(msg.sender == trader, "invalid actor");

        uint256 amount = 150;
        uint256 fee = amount / 10;
        uint256 net = amount - fee;
        uint256 reserveX = tokenX.balanceOf(address(this));
        uint256 reserveY = tokenY.balanceOf(address(this));
        uint256 output = reserveX * net / (reserveY + net);

        require(
            tokenY.transferFrom(trader, address(feeCustody), fee),
            "transfer failed"
        );
        require(tokenY.transferFrom(trader, address(this), net), "transfer failed");

        _accrueY(fee);
        require(tokenX.transfer(trader, output), "transfer failed");

        step = 4;
    }

    function partialExit() external {
        require(step == 4, "invalid step");
        require(msg.sender == lpB, "invalid actor");

        uint256 totalShares = sharesA + sharesB;
        uint256 reserveX = tokenX.balanceOf(address(this));
        uint256 reserveY = tokenY.balanceOf(address(this));
        uint256 amountX = reserveX * 200 / totalShares;
        uint256 amountY = reserveY * 200 / totalShares;

        sharesB -= 200;

        require(tokenX.transfer(lpB, amountX), "transfer failed");
        require(tokenY.transfer(lpB, amountY), "transfer failed");

        step = 5;
    }

    function claimB() external {
        require(step == 5, "invalid step");
        require(msg.sender == lpB, "invalid actor");

        uint256 amountX = pendingBX;
        uint256 amountY = pendingBY;

        pendingBX = 0;
        pendingBY = 0;

        feeCustody.releaseX(lpB, amountX);
        feeCustody.releaseY(lpB, amountY);

        step = 6;
    }

    function pendingA()
        external
        view
        returns (uint256 amountX, uint256 amountY)
    {
        return (pendingAX, pendingAY);
    }

    function pendingB()
        external
        view
        returns (uint256 amountX, uint256 amountY)
    {
        return (pendingBX, pendingBY);
    }

    function snapshot() external view returns (uint256[10] memory result) {
        result[0] = tokenX.balanceOf(address(this));
        result[1] = tokenY.balanceOf(address(this));
        result[2] = tokenX.balanceOf(address(feeCustody));
        result[3] = tokenY.balanceOf(address(feeCustody));
        result[4] = sharesA;
        result[5] = sharesB;
        result[6] = tokenX.balanceOf(trader);
        result[7] = tokenY.balanceOf(trader);
        result[8] = tokenX.balanceOf(lpB);
        result[9] = tokenY.balanceOf(lpB);
    }

    function _accrueX(uint256 fee) private {
        uint256 allocated = fee * sharesB / (sharesA + sharesB);
        pendingBX += allocated;
        pendingAX += fee - allocated;
    }

    function _accrueY(uint256 fee) private {
        uint256 allocated = fee * sharesB / (sharesA + sharesB);
        pendingBY += allocated;
        pendingAY += fee - allocated;
    }
}
