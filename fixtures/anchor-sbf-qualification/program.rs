// SPDX-License-Identifier: MIT
#![allow(unexpected_cfgs)]
use anchor_lang::prelude::*;
declare_id!("Cgy8m6ZmJbPC8fGoTgRxLSWyEUPpWzmrfbJX5kkeFdoJ");

#[program]
pub mod assurance_credit {
    use super::*;
    pub fn reconcile(ctx: Context<Reconcile>, credit: u64) -> Result<()> {
        ctx.accounts.book.credit = credit;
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
