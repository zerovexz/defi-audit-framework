// SPDX-License-Identifier: MIT
#![allow(unexpected_cfgs)]
use anchor_lang::prelude::*;
use anchor_cpi_book::{self, program::BalanceBook, CreditBook};
declare_id!("DJEo3okrdH4EPUXNPNNDxKTqRuHdaZxEhGJRcBA2ydhf");

#[program]
pub mod settlement_router {
    use super::*;
    pub fn settle(ctx: Context<Settle>, value: u64, confirmed: bool) -> Result<()> {
        let cpi = CpiContext::new(
            ctx.accounts.balance_program.to_account_info(),
            anchor_cpi_book::cpi::accounts::Reconcile {
                book: ctx.accounts.book.to_account_info(),
                authority: ctx.accounts.authority.to_account_info(),
            },
        );
        anchor_cpi_book::cpi::reconcile(cpi, value)?;
        require!(confirmed, PolicyError::NotConfirmed);
        ctx.accounts.receipt.total = value;
        Ok(())
    }
}

#[derive(Accounts)]
pub struct Settle<'info> {
    #[account(mut)]
    pub book: Account<'info, CreditBook>,
    pub authority: Signer<'info>,
    pub balance_program: Program<'info, BalanceBook>,
    #[account(mut, has_one = authority)]
    pub receipt: Account<'info, RoutingReceipt>,
}

#[account]
pub struct RoutingReceipt {
    pub authority: Pubkey,
    pub total: u64,
}

#[error_code]
pub enum PolicyError {
    #[msg("Settlement was not confirmed")]
    NotConfirmed,
}
