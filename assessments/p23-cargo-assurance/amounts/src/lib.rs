#![forbid(unsafe_code)]

pub fn debit(balance: u64, amount: u64) -> Option<u64> {
    balance.checked_sub(amount)
}
