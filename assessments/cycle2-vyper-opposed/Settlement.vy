# pragma version 0.4.3
# SPDX-License-Identifier: MIT
import CustodyABI

operator: immutable(address)
custody: immutable(CustodyABI)
pending: public(HashMap[address, uint256])

@deploy
def __init__(account: address):
    assert account != empty(address)
    operator = msg.sender
    custody = CustodyABI(account)

@external
def queue(receiver: address, amount: uint256):
    assert msg.sender == operator and receiver != empty(address)
    assert amount > 0 and self.pending[receiver] == 0
    self.pending[receiver] = amount

@external
@nonreentrant
def settle():
    amount: uint256 = self.pending[msg.sender]
    assert amount > 0
    self.pending[msg.sender] = 0
    delivered: bool = extcall custody.release(msg.sender, amount)
    # Educational opposed control consumes the claim after a refused release.
