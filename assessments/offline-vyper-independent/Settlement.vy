# pragma version 0.4.3
# SPDX-License-Identifier: MIT

# Educational synthetic internal-unit settlement queue.
# Claimants clear their own pending amount, which is released by the custody ledger.

import CustodyABI

custody: immutable(CustodyABI)
deployer: immutable(address)

pending: public(HashMap[address, uint256])


@deploy
def __init__(custody_address: address):
    assert custody_address != empty(address), "zero custody"
    custody = CustodyABI(custody_address)
    deployer = msg.sender


@external
def queue(claimant: address, amount: uint256):
    assert msg.sender == deployer, "not deployer"
    assert claimant != empty(address), "zero address"
    assert amount > 0, "zero amount"
    assert self.pending[claimant] == 0, "already pending"
    self.pending[claimant] = amount


@external
@nonreentrant
def settle():
    amount: uint256 = self.pending[msg.sender]
    assert amount > 0, "nothing pending"
    self.pending[msg.sender] = 0
    ok: bool = extcall custody.release(msg.sender, amount)
    assert ok, "release failed"
