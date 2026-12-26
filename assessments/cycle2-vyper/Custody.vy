# pragma version 0.4.3
# SPDX-License-Identifier: MIT

operator: immutable(address)
settler: public(address)
funds: uint256
paid: public(HashMap[address, uint256])

@deploy
def __init__():
    operator = msg.sender
    self.funds = 110

@external
@view
def available() -> uint256:
    return self.funds

@external
def appoint(account: address):
    assert msg.sender == operator
    assert self.settler == empty(address) and account != empty(address)
    self.settler = account

@external
def add_funding(amount: uint256):
    assert msg.sender == operator
    self.funds += amount

@external
def release(receiver: address, amount: uint256) -> bool:
    assert msg.sender == self.settler
    if self.funds < amount:
        return False
    self.funds -= amount
    self.paid[receiver] += amount
    return True
