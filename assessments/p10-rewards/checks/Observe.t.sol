// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {StakingRewards} from "../contracts/src/defi/staking-rewards/StakingRewards.sol";
import {LocalToken} from "../contracts/support/LocalToken.sol";

interface LocalClock {
    function warp(uint256 time) external;
}

contract Participant {
    function configure(StakingRewards rewards) external returns (bool) {
        (bool success,) = address(rewards).call(abi.encodeCall(rewards.setRewardsDuration, (10)));
        return success;
    }

    function join(LocalToken asset, StakingRewards rewards) external {
        asset.approve(address(rewards), 5);
        rewards.stake(5);
    }

    function claim(StakingRewards rewards) external {
        rewards.getReward();
    }
}

contract ObserveRewards {
    LocalClock private constant CLOCK = LocalClock(address(uint160(uint256(keccak256("hevm cheat code")))));
    event Observation(uint256 row, uint256 observed, uint256 a, uint256 b, uint256 c);

    function test_RecordObservations() external {
        CLOCK.warp(100);
        LocalToken asset = new LocalToken();
        LocalToken reward = new LocalToken();
        StakingRewards rewards = new StakingRewards(address(asset), address(reward));
        Participant other = new Participant();
        asset.mint(address(this), 5);
        asset.mint(address(other), 5);
        asset.approve(address(rewards), 5);
        rewards.stake(5);
        other.join(asset, rewards);
        emit Observation(1, rewards.totalSupply(), 5, 5, 0);
        emit Observation(2, other.configure(rewards) ? 1 : 0, 0, 0, 0);
        rewards.setRewardsDuration(10);
        reward.mint(address(rewards), 100);
        rewards.notifyRewardAmount(100);
        emit Observation(3, rewards.rewardRate(), 100, 1, 10);
        CLOCK.warp(105);
        emit Observation(4, rewards.earned(address(this)), 10, 5, 2);
        CLOCK.warp(110);
        emit Observation(5, rewards.earned(address(other)), 10, 10, 2);
        CLOCK.warp(111);
        emit Observation(6, rewards.lastTimeRewardApplicable(), 100, 10, 0);
        rewards.getReward();
        other.claim(rewards);
        emit Observation(7, reward.balanceOf(address(this)) + reward.balanceOf(address(other)), 50, 50, 0);
        rewards.setRewardsDuration(20);
        reward.mint(address(rewards), 60);
        rewards.notifyRewardAmount(60);
        CLOCK.warp(121);
        emit Observation(8, rewards.earned(address(this)), 3, 10, 2);
        CLOCK.warp(131);
        rewards.getReward();
        other.claim(rewards);
        emit Observation(9, reward.balanceOf(address(this)) + reward.balanceOf(address(other)), 100, 60, 0);
        emit Observation(10, reward.balanceOf(address(rewards)), 0, 0, 0);
        CLOCK.warp(132);
        (bool accepted,) = address(rewards).call(abi.encodeCall(rewards.notifyRewardAmount, (40)));
        emit Observation(11, accepted ? 1 : 0, 0, 0, 0);
        emit Observation(12, asset.balanceOf(address(rewards)), 5, 5, 0);
        // A recorder-only calibration control. The upstream state and calls remain unchanged.
        emit Observation(13, rewards.totalSupply() + 1, 5, 5, 0);
    }
}
