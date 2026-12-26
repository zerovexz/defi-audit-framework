// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "../contracts/Basket.sol";

contract BasketClaimant {
    function ask(Basket basket, uint256 amount) external { basket.request(amount); }
}

contract ObserveBasket {
    event Observation(uint256 row, uint256 value, uint256 a, uint256 b, uint256 c);
    uint256 private row;
    function put(uint256 value) private { emit Observation(++row, value, 0, 0, 0); }
    function snapshot(Basket basket, Asset a, Asset b, BasketClaimant first, BasketClaimant second) private {
        put(a.balanceOf(address(basket))); put(b.balanceOf(address(basket)));
        put(basket.supply()); put(basket.pending());
        put(a.balanceOf(address(first)) + a.balanceOf(address(second)));
        put(b.balanceOf(address(first)) + b.balanceOf(address(second)));
        put(basket.loss());
    }
    function test_RecordObservations() external {
        Asset a = new Asset(); Asset b = new Asset();
        Basket basket = new Basket(a, b);
        BasketClaimant first = new BasketClaimant(); BasketClaimant second = new BasketClaimant();
        a.mint(address(basket), 20); b.mint(address(basket), 30);
        basket.initialize(address(first), 40, address(second), 30);
        b.mint(address(this), 10); b.approve(address(basket), 10);
        snapshot(basket, a, b, first, second);
        first.ask(basket, 30); second.ask(basket, 25);
        snapshot(basket, a, b, first, second);
        b.burn(address(basket), 15);
        snapshot(basket, a, b, first, second);
        put(basket.settleOne()); snapshot(basket, a, b, first, second);
        put(basket.settleOne()); snapshot(basket, a, b, first, second);
        basket.recover(6); snapshot(basket, a, b, first, second);
        put(basket.settleOne()); put(basket.settleOne()); snapshot(basket, a, b, first, second);
        (bool accepted,) = address(first).call(abi.encodeCall(first.ask, (basket, 1000)));
        put(accepted ? 1 : 0);
        basket.recover(4); snapshot(basket, a, b, first, second);
    }
}
