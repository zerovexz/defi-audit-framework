// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import "./Asset.sol";

/// @notice Fixed two-range educational pool; ordinary supplied assets only.
contract RangePool {
    uint256 private constant SCALE = 1000000;
    uint256 private constant LOW = 1000000;
    uint256 private constant MID = 2000000;
    uint256 private constant HIGH = 3000000;
    uint256 private constant MAX = type(uint64).max;

    Asset public immutable assetX;
    Asset public immutable assetY;
    address public immutable lpA;
    address public immutable lpB;
    address public immutable trader;

    bool public initialized;
    bool private entered;
    uint256 public sqrtPrice;
    uint256 public activeLiquidity;
    uint256 public direction; // 0: initialization, 1: up, 2: down
    uint256 public reserveX;
    uint256 public reserveY;
    uint256 public feeX;
    uint256 public feeY;
    uint256 public creditAX;
    uint256 public creditAY;
    uint256 public creditBX;
    uint256 public creditBY;

    struct Segment {
        uint256 input;
        uint256 output;
        bool ownerA;
    }

    modifier locked() {
        require(!entered, "locked");
        entered = true;
        _;
        entered = false;
    }

    constructor(address x, address y, address a, address b, address t) {
        require(x != y && x.code.length > 0 && y.code.length > 0, "assets");
        require(a != address(0) && b != address(0) && t != address(0), "actors");
        require(a != b && a != t && b != t, "distinct actors");
        require(a != address(this) && b != address(this) && t != address(this), "pool actor");
        assetX = Asset(x);
        assetY = Asset(y);
        lpA = a;
        lpB = b;
        trader = t;
    }

    /// @notice Permissionless trigger; deposits require each owner's allowance.
    function bootstrap() external locked {
        require(!initialized, "initialized");
        audit();
        require(assetX.transferFrom(lpA, address(this), 200), "A X");
        require(assetY.transferFrom(lpA, address(this), 600), "A Y");
        require(assetX.transferFrom(lpB, address(this), 400), "B X");
        reserveX = 600;
        reserveY = 600;
        sqrtPrice = 1500000;
        activeLiquidity = 1200;
        initialized = true;
        audit();
    }

    function _liquidity(uint256 p, bool up) private pure returns (uint256) {
        return (p < MID || (p == MID && !up)) ? 1200 : 2400;
    }

    function _ceil(uint256 n, uint256 d) private pure returns (uint256) {
        return n / d + (n % d == 0 ? 0 : 1);
    }

    function _segment(uint256 p, uint256 q) private pure returns (Segment memory s) {
        bool up = q > p;
        uint256 l = _liquidity(p, up);
        s.ownerA = l == 1200;
        if (up) {
            s.input = _ceil(l * (q - p), SCALE);
            s.output = l * SCALE * (q - p) / (p * q);
        } else {
            s.input = _ceil(l * SCALE * (p - q), p * q);
            s.output = l * (p - q) / SCALE;
        }
    }

    function _credit(bool ownerA, bool up, uint256 amount) private {
        if (up) {
            feeY += amount;
            if (ownerA) creditAY += amount;
            else creditBY += amount;
        } else {
            feeX += amount;
            if (ownerA) creditAX += amount;
            else creditBX += amount;
        }
    }

    function move(uint256 target, uint256 gross, uint256 minOut) external locked {
        require(initialized && msg.sender == trader, "trader/initialization");
        require(target >= LOW && target <= HIGH && target != sqrtPrice, "target");
        require(gross > 0 && gross <= MAX, "gross domain");
        audit();
        uint256 p = sqrtPrice;
        bool up = target > p;
        bool crossing = (p < MID && target > MID) || (p > MID && target < MID);
        Segment memory first = _segment(p, crossing ? MID : target);
        Segment memory second;
        if (crossing) second = _segment(MID, target);
        uint256 net = first.input + second.input;
        uint256 fee = gross / 100;
        require(gross - fee == net, "net input");
        uint256 output = first.output + second.output;
        require(output > 0 && output >= minOut, "output/slippage");
        uint256 firstFee = crossing ? fee * first.input / net : fee;
        _credit(first.ownerA, up, firstFee);
        if (crossing) _credit(second.ownerA, up, fee - firstFee);
        if (up) {
            require(reserveX >= output, "X reserve");
            reserveY += net;
            reserveX -= output;
        } else {
            require(reserveY >= output, "Y reserve");
            reserveX += net;
            reserveY -= output;
        }
        sqrtPrice = target;
        direction = up ? 1 : 2;
        activeLiquidity = _liquidity(target, up);
        if (up) {
            require(assetY.transferFrom(trader, address(this), gross), "input Y");
            require(assetX.transfer(trader, output), "output X");
        } else {
            require(assetX.transferFrom(trader, address(this), gross), "input X");
            require(assetY.transfer(trader, output), "output Y");
        }
        audit();
    }

    /// @param asset 0 selects X; 1 selects Y. Partial positive claims are allowed.
    function claim(uint256 asset, uint256 amount) external locked {
        require(initialized && (msg.sender == lpA || msg.sender == lpB), "LP");
        require(asset < 2 && amount > 0, "claim domain");
        audit();
        bool a = msg.sender == lpA;
        if (asset == 0) {
            if (a) {
                require(amount <= creditAX, "credit");
                creditAX -= amount;
            } else {
                require(amount <= creditBX, "credit");
                creditBX -= amount;
            }
            feeX -= amount;
            require(assetX.transfer(msg.sender == lpA ? lpB : lpA, amount), "claim X");
        } else {
            if (a) {
                require(amount <= creditAY, "credit");
                creditAY -= amount;
            } else {
                require(amount <= creditBY, "credit");
                creditBY -= amount;
            }
            feeY -= amount;
            require(assetY.transfer(msg.sender == lpA ? lpB : lpA, amount), "claim Y");
        }
        audit();
    }

    /// @notice Reverts on custody or fee-credit inconsistency.
    function audit() public view returns (bool) {
        require(creditAX + creditBX == feeX, "X credits");
        require(creditAY + creditBY == feeY, "Y credits");
        require(assetX.balanceOf(address(this)) == reserveX + feeX, "X custody");
        require(assetY.balanceOf(address(this)) == reserveY + feeY, "Y custody");
        return true;
    }

    /// @notice Stable index layout is documented in README.md.
    function snapshot() external view returns (uint256[] memory s) {
        s = new uint256[](22);
        s[0] = initialized ? 1 : 0;
        s[1] = sqrtPrice;
        s[2] = activeLiquidity;
        s[3] = direction;
        s[4] = reserveX;
        s[5] = reserveY;
        s[6] = feeX;
        s[7] = feeY;
        s[8] = creditAX;
        s[9] = creditAY;
        s[10] = creditBX;
        s[11] = creditBY;
        s[12] = assetX.balanceOf(lpA);
        s[13] = assetY.balanceOf(lpA);
        s[14] = assetX.balanceOf(lpB);
        s[15] = assetY.balanceOf(lpB);
        s[16] = assetX.balanceOf(trader);
        s[17] = assetY.balanceOf(trader);
        s[18] = assetX.balanceOf(address(this));
        s[19] = assetY.balanceOf(address(this));
        s[20] = assetX.totalSupply();
        s[21] = assetY.totalSupply();
    }
}
