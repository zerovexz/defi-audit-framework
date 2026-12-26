# pragma version 0.4.3
# SPDX-License-Identifier: MIT

# Educational synthetic internal-unit custody ledger.
# No real assets are held or transferred; all values are internal accounting units.

deployer: immutable(address)

settler: public(address)
available: public(uint256)
paid: public(HashMap[address, uint256])


@deploy
def __init__():
    deployer = msg.sender
    self.available = 110


@external
def appoint(settlement: address):
    assert msg.sender == deployer, "not deployer"
    assert self.settler == empty(address), "already appointed"
    assert settlement != empty(address), "zero address"
    self.settler = settlement


@external
def add_funding(amount: uint256):
    assert msg.sender == deployer, "not deployer"
    self.available += amount


@external
def release(recipient: address, amount: uint256) -> bool:
    assert self.settler != empty(address), "no settler"
    assert msg.sender == self.settler, "not settler"
    if self.available < amount:
        return False
    self.available -= amount
    self.paid[recipient] += amount
    return True
