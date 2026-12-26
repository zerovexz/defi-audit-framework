# pragma version 0.4.3

admin: immutable(address)
settler: public(address)
available: public(uint256)
paid: public(HashMap[address, uint256])

@deploy
def __init__():
    admin = msg.sender
    self.available = 120

@external
def appoint(settler_: address):
    assert msg.sender == admin and self.settler == empty(address)
    assert settler_ != empty(address)
    self.settler = settler_

@external
def add_funding(amount: uint256):
    assert msg.sender == admin
    self.available += amount

@external
def release(receiver: address, amount: uint256) -> bool:
    assert msg.sender == self.settler
    if amount > self.available:
        return False
    self.available -= amount
    self.paid[receiver] += amount
    return True
