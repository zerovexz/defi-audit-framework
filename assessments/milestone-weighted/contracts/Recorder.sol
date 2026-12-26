// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Asset} from "./Asset.sol";
import {Pool} from "./Pool.sol";

/// @dev Separate wallet identity without cheatcodes. Only the deploying recorder
/// can request calls. Reverts propagate exactly, including token/allowance rollback.
contract FixtureActor {
    address public immutable controller;

    constructor() {
        controller = msg.sender;
    }

    function forward(address target, bytes calldata input)
        external returns (bytes memory result)
    {
        require(msg.sender == controller, "controller");
        (bool ok, bytes memory data) = target.call(input);
        if (!ok) {
            assembly ("memory-safe") {
                revert(add(data, 32), mload(data))
            }
        }
        return data;
    }
}

/// @notice Single-use, self-contained recorder. No expected measurement values or
/// reference labels occur in this contract; numeric operation inputs are fixture
/// inputs. Production contracts are created only in the constructor, keeping their
/// creation code out of recorder runtime. Compiler and bytecode sizes still need
/// independent measurement.
///
/// Snapshot schema, all ABI encoded:
///   State.state = abi.encode(poolStateBytes, tokenXStateBytes, tokenYStateBytes).
///   poolStateBytes = abi.encode(pool,X,Y,A,B,actualScale,uint256[17] values).
///   values = [Rx,Ry,Vx,Vy,S,sA,sB,Ix,Iy,PaX,PaY,PbX,PbY,CaX,CaY,CbX,CbY].
///   Each I/P/C numerator has denominator 600. Entitlement numerator is
///   C + shares*(I-P). The actual pool scale is recorded and independently checked.
///   tokenStateBytes = abi.encode(token,totalSupply,address[7] accounts,
///                               uint256[7] balances,uint256[49] allowances).
///   accounts = [recorder,A,B,T,pool,X,Y]; allowances are row-major owner/spender.
/// These encompass every reachable balance/allowance holder in this isolated
/// fixture and every mutable financial Pool field, not merely reported reserves.
/// Immutable actor controllers are the recorder; assets and LP identities cannot
/// change. Recorder instrumentation counters are not financial state.
///
/// Action.input is the actual Pool calldata. Action.result is Pool return data
/// on success, or propagated revert data on failure. Actual token flows are read
/// separately and compared with decoded return data. Reconciliation.evidence is
/// abi.encode(AssetAudit), whose denominator explicitly preserves rational evidence.
/// A nonintegral scalar is never rounded into an Observation: its index is instead
/// emitted as MeasurementUnavailable, which blocks complete comparison.
contract Recorder {
    uint256 private constant MAX = type(uint64).max;
    uint256 private constant SCALE = 600;

    Asset public immutable x;
    Asset public immutable y;
    Pool public immutable pool;
    FixtureActor public immutable actorA;
    FixtureActor public immutable actorB;
    FixtureActor public immutable trader;

    bool public ran;
    bool public allReconciled;
    uint256 public rowCount;
    uint256 public step;

    event Observation(uint256 index, uint256 observed, uint256 a, uint256 b, uint256 c);
    event State(uint256 step, bool afterState, bytes state);
    event Action(uint256 step, address actor, bytes input, bool committed, bytes result);
    event Reconciliation(uint256 step, uint256 asset, bytes evidence);
    event MeasurementUnavailable(uint256 index, uint256 numerator, uint256 denominator);

    struct AssetAudit {
        uint256 wallets;
        uint256 reserve;
        uint256 fees;
        uint256 custody;
        uint256 liabilityNumerator;
        uint256 denominator;
        uint256 tokenSupply;
        bool valid;
    }

    struct SwapBefore {
        uint256 rx;
        uint256 ry;
        uint256 inputWallet;
        uint256 outputWallet;
        uint256 feeInventory;
    }

    constructor() {
        Asset ax = new Asset("Fixture X", "X");
        Asset ay = new Asset("Fixture Y", "Y");
        FixtureActor aa = new FixtureActor();
        FixtureActor bb = new FixtureActor();
        FixtureActor tt = new FixtureActor();
        Pool pp = new Pool(ax, ay, address(aa), address(bb));
        x = ax;
        y = ay;
        actorA = aa;
        actorB = bb;
        trader = tt;
        pool = pp;
        FixtureActor[3] memory actors = [aa, bb, tt];
        for (uint256 i; i < 3; ++i) {
            require(ax.transfer(address(actors[i]), 30000), "fund X");
            require(ay.transfer(address(actors[i]), 30000), "fund Y");
            actors[i].forward(address(ax), abi.encodeCall(Asset.approve, (address(pp), MAX)));
            actors[i].forward(address(ay), abi.encodeCall(Asset.approve, (address(pp), MAX)));
        }
    }

    function test_RecordObservations() external {
        require(!ran, "single use");
        ran = true;
        allReconciled = true;
        emit State(0, false, _snapshot());
        _check(_reconcile());
        uint256[3] memory rounding;

        _bootstrap();
        _row(pool.supply());
        _row(pool.reserve(0));
        _row(pool.reserve(1));

        {
            (uint256 output, uint256 fee, uint256 optimal) = _trade(0, 1000);
            _row(output);
            _row(fee);
            rounding[0] = optimal;
        }
        _feeRow(address(actorA), 0);

        {
            (uint256 dx, uint256 dy) = _joinFlow();
            _row(dx);
            _row(dy);
        }
        _row(pool.supply());
        _feeRow(address(actorA), 0);
        _feeRow(address(actorB), 0);
        _row(pool.reserve(0));
        _row(pool.reserve(1));

        {
            (uint256 output, uint256 fee, uint256 optimal) = _trade(1, 1000);
            _row(output);
            _row(fee);
            rounding[1] = optimal;
        }
        _row(pool.reserve(0));
        _row(pool.reserve(1));
        _feeRow(address(actorA), 1);
        _feeRow(address(actorB), 1);

        {
            (uint256 dx, uint256 dy) = _outFlow(
                actorA, abi.encodeCall(Pool.exit, (uint256(50)))
            );
            _row(dx);
            _row(dy);
        }
        _row(pool.supply());
        _row(pool.shares(address(actorA)));
        _row(pool.shares(address(actorB)));
        _feeRow(address(actorA), 0);
        _feeRow(address(actorA), 1);

        {
            (uint256 output, uint256 fee, uint256 optimal) = _trade(0, 600);
            _row(output);
            _row(fee);
            rounding[2] = optimal;
        }
        _row(pool.reserve(0));
        _row(pool.reserve(1));
        _feeRow(address(actorA), 0);
        _feeRow(address(actorB), 0);
        _feeRow(address(actorA), 1);
        _feeRow(address(actorB), 1);
        _row(pool.fees(0));
        _row(pool.fees(1));

        _reject(actorB, abi.encodeCall(Pool.join, (uint256(0), uint256(0), uint256(0))));
        _reject(actorB, abi.encodeCall(Pool.join, (uint256(1), uint256(1), uint256(1))));
        _reject(actorA, abi.encodeCall(Pool.exit, (uint256(51))));
        _reject(trader, abi.encodeCall(Pool.swap, (uint256(0), uint256(100), MAX)));
        _reject(actorA, abi.encodeCall(Pool.claim, (uint256(13), uint256(5))));
        _reject(trader, abi.encodeCall(Pool.swap, (uint256(0), uint256(31000), uint256(0))));

        {
            (uint256 dx, uint256 dy) = _outFlow(
                actorA, abi.encodeCall(Pool.claim, (uint256(12), uint256(5)))
            );
            _row(dx);
            _row(dy);
        }
        {
            (uint256 dx, uint256 dy) = _outFlow(
                actorB, abi.encodeCall(Pool.claim, (uint256(4), uint256(5)))
            );
            _row(dx);
            _row(dy);
        }
        _reject(actorA, abi.encodeCall(Pool.claim, (uint256(1), uint256(0))));
        _reject(actorB, abi.encodeCall(Pool.claim, (uint256(1), uint256(0))));

        _row(pool.fees(0));
        _row(pool.fees(1));
        _liabilityRow(0);
        _liabilityRow(1);
        _row(x.balanceOf(address(actorA)));
        _row(y.balanceOf(address(actorA)));
        _row(x.balanceOf(address(actorB)));
        _row(y.balanceOf(address(actorB)));
        _row(x.balanceOf(address(trader)));
        _row(y.balanceOf(address(trader)));
        _row(_conservation(0));
        _row(_conservation(1));
        _row(rounding[0]);
        _row(rounding[1]);
        _row(rounding[2]);
        _row(allReconciled ? 1 : 0);
    }

    function _bootstrap() private {
        (bool ok, bytes memory result,) = _act(
            actorA, abi.encodeCall(Pool.bootstrap, ()), true
        );
        _wordReturn(ok, result, pool.supply());
    }

    function _joinFlow() private returns (uint256 dx, uint256 dy) {
        uint256 beforeX = x.balanceOf(address(actorB));
        uint256 beforeY = y.balanceOf(address(actorB));
        (bool ok, bytes memory result,) = _act(
            actorB,
            abi.encodeCall(Pool.join, (uint256(100), uint256(10990), uint256(8280))),
            true
        );
        dx = _spent(beforeX, x.balanceOf(address(actorB)));
        dy = _spent(beforeY, y.balanceOf(address(actorB)));
        _pairReturn(ok, result, dx, dy);
    }

    function _outFlow(FixtureActor actor, bytes memory input)
        private returns (uint256 dx, uint256 dy)
    {
        uint256 beforeX = x.balanceOf(address(actor));
        uint256 beforeY = y.balanceOf(address(actor));
        (bool ok, bytes memory result,) = _act(actor, input, true);
        dx = _gained(beforeX, x.balanceOf(address(actor)));
        dy = _gained(beforeY, y.balanceOf(address(actor)));
        _pairReturn(ok, result, dx, dy);
    }

    function _trade(uint256 asset, uint256 gross)
        private returns (uint256 output, uint256 fee, uint256 optimal)
    {
        SwapBefore memory pre;
        pre.rx = pool.reserve(0);
        pre.ry = pool.reserve(1);
        pre.inputWallet = _asset(asset).balanceOf(address(trader));
        pre.outputWallet = _asset(1 - asset).balanceOf(address(trader));
        pre.feeInventory = pool.fees(asset);
        (bool ok, bytes memory result,) = _act(
            trader, abi.encodeCall(Pool.swap, (asset, gross, uint256(0))), true
        );
        output = _gained(pre.outputWallet, _asset(1 - asset).balanceOf(address(trader)));
        fee = _gained(pre.feeInventory, pool.fees(asset));
        _wordReturn(ok, result, output);
        _check(_spent(pre.inputWallet, _asset(asset).balanceOf(address(trader))) == gross);
        _check(_swapFlows(pre, asset, gross, output, fee));
        optimal = _optimal(pre.rx, pre.ry, asset, output) ? 1 : 0;
        _check(optimal == 1);
    }

    function _swapFlows(
        SwapBefore memory pre, uint256 asset, uint256 gross,
        uint256 output, uint256 fee
    ) private view returns (bool) {
        if (fee > gross) return false;
        uint256 oldInput = asset == 0 ? pre.rx : pre.ry;
        uint256 oldOutput = asset == 0 ? pre.ry : pre.rx;
        uint256 newInput = pool.reserve(asset);
        uint256 newOutput = pool.reserve(1 - asset);
        return newInput >= oldInput && newOutput <= oldOutput
            && newInput - oldInput == gross - fee
            && oldOutput - newOutput == output;
    }

    function _optimal(uint256 px, uint256 py, uint256 asset, uint256 output)
        private view returns (bool)
    {
        uint256 nx = pool.reserve(0);
        uint256 ny = pool.reserve(1);
        if (px > MAX || py > MAX || nx > MAX || ny > MAX || output == 0) return false;
        uint256 oldK = px * px * py;
        if (nx * nx * ny < oldK) return false;
        if (asset == 0) {
            if (ny == 0 || ny > py || py - ny != output || nx <= px) return false;
            return nx * nx * (ny - 1) < oldK;
        }
        if (nx == 0 || nx > px || px - nx != output || ny <= py) return false;
        return (nx - 1) * (nx - 1) * ny < oldK;
    }

    function _reject(FixtureActor actor, bytes memory input) private {
        (bool ok,, bool unchanged) = _act(actor, input, false);
        bool preserved = !ok && unchanged;
        _check(preserved);
        _row(preserved ? 1 : 0);
    }

    function _act(FixtureActor actor, bytes memory input, bool wanted)
        private returns (bool ok, bytes memory result, bool unchanged)
    {
        ++step;
        bytes memory beforeState = _snapshot();
        emit State(step, false, beforeState);
        bytes memory outer;
        (ok, outer) = address(actor).call(
            abi.encodeCall(FixtureActor.forward, (address(pool), input))
        );
        if (ok) result = abi.decode(outer, (bytes));
        else result = outer;
        bytes memory afterState = _snapshot();
        unchanged = keccak256(beforeState) == keccak256(afterState);
        emit State(step, true, afterState);
        emit Action(step, address(actor), input, ok, result);
        _check(ok == wanted);
        _check(_reconcile());
    }

    function _wordReturn(bool ok, bytes memory result, uint256 actual) private {
        if (!ok || result.length != 32) {
            _check(false);
            return;
        }
        _check(abi.decode(result, (uint256)) == actual);
    }

    function _pairReturn(bool ok, bytes memory result, uint256 dx, uint256 dy) private {
        if (!ok || result.length != 64) {
            _check(false);
            return;
        }
        (uint256 rx, uint256 ry) = abi.decode(result, (uint256, uint256));
        _check(rx == dx && ry == dy);
    }

    function _spent(uint256 beforeValue, uint256 afterValue) private returns (uint256) {
        if (afterValue > beforeValue) {
            _check(false);
            return 0;
        }
        return beforeValue - afterValue;
    }

    function _gained(uint256 beforeValue, uint256 afterValue) private returns (uint256) {
        if (afterValue < beforeValue) {
            _check(false);
            return 0;
        }
        return afterValue - beforeValue;
    }

    function _check(bool condition) private {
        if (!condition) allReconciled = false;
    }

    function _row(uint256 value) private {
        require(rowCount < 64, "row limit");
        emit Observation(++rowCount, value, 0, 0, 0);
    }

    function _fractionRow(uint256 numerator, bool valid) private {
        if (!valid || numerator % SCALE != 0) {
            require(rowCount < 64, "row limit");
            emit MeasurementUnavailable(++rowCount, numerator, SCALE);
            _check(false);
            return;
        }
        _row(numerator / SCALE);
    }

    function _feeRow(address actor, uint256 asset) private {
        (uint256 n, bool valid) = _numerator(actor, asset);
        _fractionRow(n, valid);
    }

    function _liabilityRow(uint256 asset) private {
        (uint256 na, bool va) = _numerator(address(actorA), asset);
        (uint256 nb, bool vb) = _numerator(address(actorB), asset);
        _fractionRow(na + nb, va && vb);
    }

    function _numerator(address actor, uint256 asset)
        private view returns (uint256 n, bool valid)
    {
        uint256 s = pool.shares(actor);
        uint256 i = pool.index(asset);
        uint256 p = pool.checkpoint(actor, asset);
        uint256 c = pool.credit(actor, asset);
        if (s > MAX || i > MAX || p > MAX || c > MAX || p > i) return (0, false);
        n = c + s * (i - p);
        valid = n <= MAX;
    }

    function _conservation(uint256 asset) private view returns (uint256) {
        Asset token = _asset(asset);
        return token.balanceOf(address(actorA)) + token.balanceOf(address(actorB))
            + token.balanceOf(address(trader)) + pool.reserve(asset) + pool.fees(asset);
    }

    function _reconcile() private returns (bool valid) {
        uint256 s = pool.supply();
        uint256 sa = pool.shares(address(actorA));
        uint256 sb = pool.shares(address(actorB));
        valid = s <= MAX && sa <= MAX && sb <= MAX && s == sa + sb
            && pool.SCALE() == SCALE;
        if (s == 0) {
            valid = valid && pool.reserve(0) == 0 && pool.reserve(1) == 0;
        } else {
            valid = valid && pool.reserve(0) > 0 && pool.reserve(1) > 0;
        }
        bool vx = _auditAsset(0);
        bool vy = _auditAsset(1);
        return valid && vx && vy;
    }

    function _auditAsset(uint256 asset) private returns (bool) {
        Asset token = _asset(asset);
        AssetAudit memory audit;
        audit.wallets = token.balanceOf(address(actorA))
            + token.balanceOf(address(actorB)) + token.balanceOf(address(trader));
        audit.reserve = pool.reserve(asset);
        audit.fees = pool.fees(asset);
        audit.custody = token.balanceOf(address(pool));
        audit.denominator = SCALE;
        audit.tokenSupply = token.totalSupply();
        (uint256 na, bool va) = _numerator(address(actorA), asset);
        (uint256 nb, bool vb) = _numerator(address(actorB), asset);
        audit.liabilityNumerator = na + nb;
        audit.valid = va && vb && audit.reserve <= MAX && audit.fees <= MAX
            && audit.custody == audit.reserve + audit.fees
            && audit.wallets + audit.reserve + audit.fees == audit.tokenSupply
            && audit.liabilityNumerator == audit.fees * SCALE
            && token.balanceOf(address(this)) == 0
            && token.balanceOf(address(x)) == 0
            && token.balanceOf(address(y)) == 0;
        emit Reconciliation(step, asset, abi.encode(audit));
        return audit.valid;
    }

    function _asset(uint256 asset) private view returns (Asset) {
        return asset == 0 ? x : y;
    }

    function _accounts() private view returns (address[7] memory accounts) {
        accounts[0] = address(this);
        accounts[1] = address(actorA);
        accounts[2] = address(actorB);
        accounts[3] = address(trader);
        accounts[4] = address(pool);
        accounts[5] = address(x);
        accounts[6] = address(y);
    }

    function _tokenState(Asset token) private view returns (bytes memory) {
        address[7] memory accounts = _accounts();
        uint256[7] memory balances;
        uint256[49] memory allowances;
        for (uint256 i; i < 7; ++i) {
            balances[i] = token.balanceOf(accounts[i]);
            for (uint256 j; j < 7; ++j) {
                allowances[i * 7 + j] = token.allowance(accounts[i], accounts[j]);
            }
        }
        return abi.encode(address(token), token.totalSupply(), accounts, balances, allowances);
    }

    function _poolState() private view returns (bytes memory) {
        uint256[17] memory v;
        v[0] = pool.reserve(0);
        v[1] = pool.reserve(1);
        v[2] = pool.fees(0);
        v[3] = pool.fees(1);
        v[4] = pool.supply();
        v[5] = pool.shares(address(actorA));
        v[6] = pool.shares(address(actorB));
        v[7] = pool.index(0);
        v[8] = pool.index(1);
        v[9] = pool.checkpoint(address(actorA), 0);
        v[10] = pool.checkpoint(address(actorA), 1);
        v[11] = pool.checkpoint(address(actorB), 0);
        v[12] = pool.checkpoint(address(actorB), 1);
        v[13] = pool.credit(address(actorA), 0);
        v[14] = pool.credit(address(actorA), 1);
        v[15] = pool.credit(address(actorB), 0);
        v[16] = pool.credit(address(actorB), 1);
        return abi.encode(
            address(pool), address(x), address(y), address(actorA), address(actorB),
            pool.SCALE(), v
        );
    }

    function _snapshot() private view returns (bytes memory) {
        return abi.encode(_poolState(), _tokenState(x), _tokenState(y));
    }
}
