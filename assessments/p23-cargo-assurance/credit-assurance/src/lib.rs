#![forbid(unsafe_code)]

pub fn bounded_debit(balance: u64, amount: u64) -> Option<u64> {
    amounts::debit(balance, amount)
}

pub fn fixed_nonzero_divisor(numerator: u64) -> u64 {
    numerator.checked_div(2).unwrap()
}
