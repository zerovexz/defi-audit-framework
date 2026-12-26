#![forbid(unsafe_code)]

pub fn reviewed_transfer(debit: u64, credit: u64, amount: u64) -> Option<(u64, u64)> {
    Some((amounts::debit(debit, amount)?, amounts::credit(credit, amount)?))
}

// A lint control in a project-owned synthetic library.
pub fn unchecked_control(balance: u64, amount: u64) -> u64 {
    balance + amount
}
