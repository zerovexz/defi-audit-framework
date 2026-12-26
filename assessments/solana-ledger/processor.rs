// SPDX-License-Identifier: MIT
// Educational native SVM processor. This is not an SBF build or deployed program.
// This pinned runtime still exposes the executable flag through its deprecated getter.
#![allow(deprecated)]
use solana_program_runtime::declare_process_instruction;
use solana_instruction_error::InstructionError;

declare_process_instruction!(Ledger, 500, |context| {
    let instruction = context.transaction_context.get_current_instruction_context()?;
    if instruction.get_number_of_instruction_accounts() != 3 {
        return Err(InstructionError::Custom(1));
    }
    let data = instruction.get_instruction_data();
    if data.len() != 9 || data[0] != 1 {
        return Err(InstructionError::Custom(2));
    }
    if !instruction.is_instruction_account_signer(0)? {
        return Err(InstructionError::Custom(3));
    }
    if !instruction.is_instruction_account_writable(1)? || !instruction.is_instruction_account_writable(2)? {
        return Err(InstructionError::Custom(4));
    }
    if instruction.get_key_of_instruction_account(1)? == instruction.get_key_of_instruction_account(2)? {
        return Err(InstructionError::Custom(5));
    }
    let authority = instruction.get_key_of_instruction_account(0)?.to_bytes();
    let program = instruction.get_program_key()?;
    let mut from = instruction.try_borrow_instruction_account(1)?;
    let mut to = instruction.try_borrow_instruction_account(2)?;
    if from.get_owner() != program || to.get_owner() != program {
        return Err(InstructionError::Custom(6));
    }
    if from.is_executable() || to.is_executable() || from.get_data().len() != 48 || to.get_data().len() != 48
        || &from.get_data()[..8] != b"LEDGER01" || &to.get_data()[..8] != b"LEDGER01" {
        return Err(InstructionError::Custom(7));
    }
    if from.get_data()[8..40] != authority {
        return Err(InstructionError::Custom(8));
    }
    let amount = u64::from_le_bytes(data[1..9].try_into().unwrap());
    if amount == 0 { return Err(InstructionError::Custom(9)); }
    let debit = u64::from_le_bytes(from.get_data()[40..48].try_into().unwrap());
    let credit = u64::from_le_bytes(to.get_data()[40..48].try_into().unwrap());
    let remaining = debit.checked_sub(amount).ok_or(InstructionError::Custom(10))?;
    let delivered = credit.checked_add(amount).ok_or(InstructionError::Custom(11))?;
    from.get_data_mut()?[40..48].copy_from_slice(&remaining.to_le_bytes());
    to.get_data_mut()?[40..48].copy_from_slice(&delivered.to_le_bytes());
    Ok(())
});
