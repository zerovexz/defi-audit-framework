# SPDX-License-Identifier: MIT
#pragma version 0.4.3

import components.ShareMath as share_math

@external
@pure
def preview_deposit(assets: uint256, total_supply: uint256, managed_assets: uint256) -> uint256:
    return share_math.proportional(assets, total_supply, managed_assets)
