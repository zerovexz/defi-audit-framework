// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {CPAMM} from "../contracts/src/defi/constant-product-amm/CPAMM.sol";
import {LocalToken} from "../contracts/support/LocalToken.sol";

contract ObservePool {
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        LocalToken x = new LocalToken();
        LocalToken y = new LocalToken();
        CPAMM pool = new CPAMM(address(x), address(y));
        x.mint(address(this), 11000);
        y.mint(address(this), 20000);
        x.approve(address(pool), 11000);
        y.approve(address(pool), 20000);
        pool.addLiquidity(10000, 20000);
        emit Observation(1, pool.totalSupply(), 200000000, 0, 0);
        uint256 out = pool.swap(address(x), 1000);
        emit Observation(2, out, 20000, 997, 10997);
        emit Observation(3, pool.reserve0(), 10000, 1000, 0);
        emit Observation(4, pool.reserve1(), 20000, out, 0);
    }
}
