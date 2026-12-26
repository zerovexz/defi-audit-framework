// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Asset} from "./Asset.sol";

/// @notice Fixed X:Y weights 2:1; trading invariant X^2*Y.
/// Monetary/share fields are checked u64 values stored in uint256 slots.
/// Fee quantities are exact numerators with denominator SCALE, never rounded.
/// Only denominators representable on the 1/600 grid are supported. Accrual
/// explicitly rejects fee*600/supply when nonintegral. Scaled index, checkpoint,
/// credit and entitlement numerators must also fit u64. These are deliberate
/// representation limits, not support for arbitrary rational fee histories.
/// This package's Asset is exact-transfer and has no callbacks. Direct donations,
/// arbitrary tokens, final closure and production deployment are outside scope.
contract Pool {
    uint256 public constant MAX = type(uint64).max;
    uint256 public constant SCALE = 600;
    Asset public immutable X;
    Asset public immutable Y;
    address public immutable lpA;
    address public immutable lpB;

    uint256[2] public reserve;
    uint256[2] public fees;
    uint256[2] public index;
    uint256 public supply;
    mapping(address => uint256) public shares;
    mapping(address => uint256[2]) public checkpoint;
    mapping(address => uint256[2]) public credit;

    constructor(Asset x_, Asset y_, address a_, address b_) {
        require(address(x_) != address(0) && address(y_) != address(0), "assets");
        require(address(x_) != address(y_), "distinct assets");
        require(a_ != address(0) && b_ != address(0) && a_ != b_, "LPs");
        X = x_;
        Y = y_;
        lpA = a_;
        lpB = b_;
    }

    function bootstrap() external returns (uint256 minted) {
        require(msg.sender == lpA && supply == 0, "bootstrap");
        require(reserve[0] == 0 && reserve[1] == 0, "not empty");
        _settle(msg.sender);
        reserve[0] = 10000;
        reserve[1] = 10000;
        shares[msg.sender] = 100;
        supply = 100;
        require(X.transferFrom(msg.sender, address(this), 10000), "take X");
        require(Y.transferFrom(msg.sender, address(this), 10000), "take Y");
        _audit();
        return 100;
    }

    function join(uint256 q, uint256 dx, uint256 dy)
        external returns (uint256, uint256)
    {
        _lp(msg.sender);
        _u64(q);
        _u64(dx);
        _u64(dy);
        require(q > 0 && supply > 0, "join domain");
        uint256 nx = reserve[0] * q;
        uint256 ny = reserve[1] * q;
        require(nx % supply == 0 && ny % supply == 0, "nonintegral join");
        require(dx == nx / supply && dy == ny / supply, "proportion");
        _settle(msg.sender);
        reserve[0] = _add64(reserve[0], dx);
        reserve[1] = _add64(reserve[1], dy);
        shares[msg.sender] = _add64(shares[msg.sender], q);
        supply = _add64(supply, q);
        require(X.transferFrom(msg.sender, address(this), dx), "take X");
        require(Y.transferFrom(msg.sender, address(this), dy), "take Y");
        _audit();
        return (dx, dy);
    }

    function exit(uint256 q) external returns (uint256 dx, uint256 dy) {
        _lp(msg.sender);
        _u64(q);
        require(q > 0 && q <= shares[msg.sender] && q < supply, "exit domain");
        dx = reserve[0] * q / supply;
        dy = reserve[1] * q / supply;
        require(dx > 0 && dy > 0, "zero exit");
        _settle(msg.sender);
        shares[msg.sender] -= q;
        supply -= q;
        reserve[0] -= dx;
        reserve[1] -= dy;
        require(X.transfer(msg.sender, dx), "pay X");
        require(Y.transfer(msg.sender, dy), "pay Y");
        _audit();
    }

    function swap(uint256 asset, uint256 gross, uint256 minOut)
        external returns (uint256 output)
    {
        require(asset < 2 && supply > 0, "swap domain");
        _u64(gross);
        _u64(minOut);
        require(gross > 0, "zero input");
        uint256 fee = gross / 100;
        uint256 net = gross - fee;
        uint256 nextInput = _add64(reserve[asset], net);
        output = _quote(asset, nextInput);
        require(output > 0 && output < reserve[1 - asset], "zero output");
        // Opposed control: report a zero-output logical failure but retain debit.
        // EVM REVERT would roll back atomically; this intentionally omits REVERT.
        if (output < minOut) {
            require(_asset(asset).transferFrom(msg.sender, address(this), gross), "take");
            return 0;
        }
        _accrue(asset, fee);
        reserve[asset] = nextInput;
        reserve[1 - asset] -= output;
        require(_asset(asset).transferFrom(msg.sender, address(this), gross), "take");
        require(_asset(1 - asset).transfer(msg.sender, output), "pay");
        _audit();
    }

    function claim(uint256 dx, uint256 dy) external returns (uint256, uint256) {
        _lp(msg.sender);
        _u64(dx);
        _u64(dy);
        require(dx + dy > 0, "zero claim");
        _settle(msg.sender);
        require(dx * SCALE <= credit[msg.sender][0], "X entitlement");
        require(dy * SCALE <= credit[msg.sender][1], "Y entitlement");
        require(dx <= fees[0] && dy <= fees[1], "fee inventory");
        credit[msg.sender][0] -= dx * SCALE;
        credit[msg.sender][1] -= dy * SCALE;
        fees[0] -= dx;
        fees[1] -= dy;
        require(X.transfer(msg.sender, dx), "claim X");
        require(Y.transfer(msg.sender, dy), "claim Y");
        _audit();
        return (dx, dy);
    }

    function _quote(uint256 asset, uint256 nextInput)
        private view returns (uint256)
    {
        // Checked u64 reserves imply K < 2^192 and squared reserves < 2^128.
        uint256 k = reserve[0] * reserve[0] * reserve[1];
        if (asset == 0) {
            uint256 denominator = nextInput * nextInput;
            uint256 retained = k / denominator;
            if (k % denominator != 0) retained += 1;
            return reserve[1] - retained;
        }
        uint256 retainedX = _sqrtFloor(k / nextInput);
        if (retainedX * retainedX * nextInput < k) retainedX += 1;
        return reserve[0] - retainedX;
    }

    function _sqrtFloor(uint256 n) private pure returns (uint256) {
        // Here n <= the square of a u64 reserve. Upper endpoint is exclusive.
        require(n < (uint256(1) << 128), "sqrt domain");
        uint256 low;
        uint256 high = uint256(1) << 64;
        while (high - low > 1) {
            uint256 mid = low + (high - low) / 2;
            if (mid * mid <= n) low = mid;
            else high = mid;
        }
        return low;
    }

    function _accrue(uint256 asset, uint256 fee) private {
        uint256 numerator = fee * SCALE;
        require(numerator % supply == 0, "unsupported fee denominator");
        uint256 increment = numerator / supply;
        index[asset] = _add64(index[asset], increment);
        fees[asset] = _add64(fees[asset], fee);
    }

    function _owed(address actor, uint256 asset) private view returns (uint256 n) {
        require(checkpoint[actor][asset] <= index[asset], "checkpoint");
        n = credit[actor][asset]
            + shares[actor] * (index[asset] - checkpoint[actor][asset]);
        _u64(n);
    }

    function _settle(address actor) private {
        for (uint256 j; j < 2; ++j) {
            credit[actor][j] = _owed(actor, j);
            checkpoint[actor][j] = index[j];
        }
    }

    function _audit() private view {
        _u64(supply);
        _u64(shares[lpA]);
        _u64(shares[lpB]);
        require(supply == shares[lpA] + shares[lpB], "share sum");
        if (supply == 0) {
            require(reserve[0] == 0 && reserve[1] == 0, "empty reserves");
        } else {
            require(reserve[0] > 0 && reserve[1] > 0, "positive reserves");
        }
        for (uint256 j; j < 2; ++j) {
            _u64(reserve[j]);
            _u64(fees[j]);
            _u64(index[j]);
            _u64(checkpoint[lpA][j]);
            _u64(checkpoint[lpB][j]);
            _u64(credit[lpA][j]);
            _u64(credit[lpB][j]);
            require(_asset(j).balanceOf(address(this)) == reserve[j] + fees[j], "custody");
            require(_owed(lpA, j) + _owed(lpB, j) == fees[j] * SCALE, "liabilities");
        }
    }

    function _asset(uint256 j) private view returns (Asset) {
        return j == 0 ? X : Y;
    }

    function _lp(address actor) private view {
        require(actor == lpA || actor == lpB, "LP only");
    }

    function _u64(uint256 value) private pure {
        require(value <= MAX, "u64");
    }

    function _add64(uint256 a, uint256 b) private pure returns (uint256 n) {
        n = a + b;
        _u64(n);
    }
}
