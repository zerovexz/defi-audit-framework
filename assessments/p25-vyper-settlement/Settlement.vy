# pragma version 0.4.3
import CustodyABI

admin: immutable(address)
custody: immutable(CustodyABI)
pending: public(HashMap[address, uint256])

@deploy
def __init__(custody_: address):
    admin = msg.sender
    custody = CustodyABI(custody_)

@external
def queue(receiver: address, amount: uint256):
    assert msg.sender == admin and amount != 0 and self.pending[receiver] == 0
    self.pending[receiver] = amount

@external
@nonreentrant
def settle():
    amount: uint256 = self.pending[msg.sender]
    assert amount != 0
    assert extcall custody.release(msg.sender, amount)
    self.pending[msg.sender] = 0
