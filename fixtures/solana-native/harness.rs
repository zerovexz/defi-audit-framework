// SPDX-License-Identifier: MIT
// Fixed observer for explicitly admitted educational native processors.
mod processor;
use litesvm::{LiteSVM, types::FailedTransactionMetadata};
use solana_account::{Account, ReadableAccount};
use solana_address::Address;
use solana_instruction::{Instruction, AccountMeta};
use solana_keypair::Keypair;
use solana_message::Message;
use solana_signer::Signer;
use solana_transaction::Transaction;
use solana_transaction_error::TransactionError;
use solana_instruction_error::InstructionError;
use serde_json::{json, Value};
use solana_program_runtime::solana_sbpf::program::BuiltinFunctionDefinition;

fn hex(bytes: &[u8]) -> String { bytes.iter().map(|value| format!("{value:02x}")).collect() }
fn snapshot(svm: &LiteSVM, keys: &[Address]) -> Value {
    Value::Array(keys.iter().map(|key| {
        let account = svm.get_account(key).unwrap();
        json!({"address":hex(key.as_ref()),"owner":hex(account.owner.as_ref()),
            "lamports":account.lamports,"executable":account.executable,"data":hex(&account.data)})
    }).collect())
}
fn failure(error: FailedTransactionMetadata) -> Value {
    let (index, code, kind) = match error.err {
        TransactionError::InstructionError(index, InstructionError::Custom(code)) => (Some(index),Some(code),"custom".to_string()),
        TransactionError::InstructionError(index, value) => (Some(index),None,format!("{value:?}")),
        value => (None,None,format!("{value:?}")),
    };
    json!({"status":"rejected","index":index,"code":code,"kind":kind,
        "fee":error.meta.fee,"compute_units":error.meta.compute_units_consumed})
}
fn main() {
    let raw = std::fs::read_to_string(std::env::args().nth(1).expect("scenario path")).unwrap();
    let scenarios: Value = serde_json::from_str(&raw).unwrap();
    let program = Address::new_from_array([42;32]);
    'cases: for case in scenarios["cases"].as_array().unwrap() {
        let mut svm = LiteSVM::default().with_mainnet_features().with_builtins()
            .with_lamports(1_000_000_000_000_000).with_sysvars().with_feature_accounts()
            .with_sigverify(true).with_blockhash_check(true);
        svm.add_builtin(program, processor::Ledger::register);
        let payer = Keypair::new_from_array([7;32]);
        let authority = Keypair::new_from_array([11;32]);
        let stranger = Keypair::new_from_array([12;32]);
        let from = Address::new_from_array([21;32]); let to = Address::new_from_array([22;32]);
        let keys = [payer.pubkey(),authority.pubkey(),stranger.pubkey(),from,to,program];
        for key in keys.iter().take(3) { svm.airdrop(key,1_000_000_000).unwrap(); }
        let mode = case["mode"].as_str().unwrap();
        let balances = case["balances"].as_array().unwrap();
        for (index,key) in [from,to].iter().enumerate() {
            let mut data = b"LEDGER01".to_vec(); data.extend_from_slice(authority.pubkey().as_ref());
            data.extend_from_slice(&balances[index].as_u64().unwrap().to_le_bytes());
            if (mode == "wrong-type" && index == 0) || (mode == "destination-type" && index == 1) { data[0]=0; }
            if (mode == "short-data" && index == 0) || (mode == "destination-short" && index == 1) { data.truncate(47); }
            if mode == "long-data" && index == 0 { data.push(0); }
            if mode == "different-destination-authority" && index == 1 {
                data[8..40].copy_from_slice(stranger.pubkey().as_ref());
            }
            let owner = if (mode == "wrong-owner" && index == 0) || (mode == "destination-owner" && index == 1) {
                Address::new_from_array([99;32]) } else { program };
            let executable = (mode == "executable" && index == 0) || (mode == "destination-executable" && index == 1);
            if let Err(error) = svm.set_account(*key,Account{lamports:1_000_000_000,data,owner,executable,rent_epoch:0}) {
                println!("{}",json!({"id":case["id"],"setup":{"status":"rejected",
                    "account":hex(key.as_ref()),"error":format!("{error:?}")}}));
                continue 'cases;
            }
        }
        let mut instructions = vec![];
        for amount in case["amounts"].as_array().unwrap() {
            let authority_key = if mode == "wrong-authority" { stranger.pubkey() } else { authority.pubkey() };
            let mut data = vec![1]; data.extend_from_slice(&amount.as_u64().unwrap().to_le_bytes());
            if mode == "bad-framing" { data.push(0); }
            if mode == "short-framing" { data.pop(); }
            if mode == "wrong-version" { data[0]=2; }
            let mut accounts = vec![AccountMeta::new_readonly(authority_key,mode != "missing-signer"),
                AccountMeta{pubkey:from,is_signer:false,is_writable:mode != "readonly"},
                AccountMeta{pubkey:if mode == "alias" { from } else { to },is_signer:false,
                    is_writable:mode != "destination-readonly"}];
            if mode == "missing-account" { accounts.pop(); }
            if mode == "extra-account" { accounts.push(AccountMeta::new_readonly(stranger.pubkey(),false)); }
            instructions.push(Instruction{program_id:program,accounts,data});
        }
        let mut signers=vec![&payer];
        if mode != "missing-signer" { signers.push(if mode == "wrong-authority" { &stranger } else { &authority }); }
        let transaction=Transaction::new(&signers,Message::new(&instructions,Some(&payer.pubkey())),svm.latest_blockhash());
        let before=snapshot(&svm,&keys);
        let simulation=match svm.simulate_transaction(transaction.clone()) {
            Ok(info) => json!({"status":"committed","fee":info.meta.fee,"compute_units":info.meta.compute_units_consumed,
                "post_accounts":info.post_accounts.iter().map(|(key,account)| json!({"address":hex(key.as_ref()),
                    "data":hex(account.data()),"lamports":account.lamports(),"owner":hex(account.owner().as_ref()),
                    "executable":account.executable()})).collect::<Vec<_>>()}),
            Err(error) => failure(error),
        };
        let after_simulation=snapshot(&svm,&keys);
        let result=match svm.send_transaction(transaction) {
            Ok(meta) => json!({"status":"committed","fee":meta.fee,"compute_units":meta.compute_units_consumed}),
            Err(error) => failure(error),
        };
        let after=snapshot(&svm,&keys);
        println!("{}",json!({"id":case["id"],"program":hex(program.as_ref()),"before":before,
            "simulation":simulation,"after_simulation":after_simulation,"result":result,"after":after}));
    }
}
