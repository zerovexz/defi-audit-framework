// SPDX-License-Identifier: MIT
#![allow(unexpected_cfgs)]
use anchor_lang::prelude::*;
declare_id!("DEKVuWHr2ym1FPGrx53JfSh5Bk5RuWGR8rdmYo7SEJNx");

#[program]
pub mod balance_book {
    use super::*;
    pub fn reconcile(ctx: Context<Reconcile>, value: u64) -> Result<()> {
        ctx.accounts.book.credit = value;
        Ok(())
    }
}

#[derive(Accounts)]
pub struct Reconcile<'info> {
    #[account(mut, has_one = authority)]
    pub book: Account<'info, CreditBook>,
    pub authority: Signer<'info>,
}

#[account]
pub struct CreditBook {
    pub authority: Pubkey,
    pub credit: u64,
}
