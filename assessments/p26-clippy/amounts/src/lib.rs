#![forbid(unsafe_code)]

pub fn debit(balance: u64, amount: u64) -> Option<u64> {
    balance.checked_sub(amount)
}

pub fn credit(balance: u64, amount: u64) -> Option<u64> {
    balance.checked_add(amount)
}
