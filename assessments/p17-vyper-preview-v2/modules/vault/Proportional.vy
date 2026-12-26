# SPDX-License-Identifier: MIT
#pragma version 0.4.3

@external
@pure
def preview_deposit(assets: uint256, total_supply: uint256, managed_assets: uint256) -> uint256:
    assert assets <= (2**128 - 1)
    assert total_supply <= (2**128 - 1)
    assert managed_assets <= (2**128 - 1)

    if total_supply == 0:
        assert managed_assets == 0
        return assets

    assert managed_assets != 0
    complete: uint256 = assets // managed_assets
    residual: uint256 = assets % managed_assets
    return complete * total_supply + residual * total_supply // managed_assets
