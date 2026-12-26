// SPDX-License-Identifier: MIT
pub fn settle(cash: u64,reserve: u64,amount: u64) -> Option<(u64,u64)> {
    if amount == 0 { return None; }
    let remaining=cash.checked_sub(amount)?;
    let credited=reserve.checked_add(amount)?;
    Some((remaining,credited))
}
