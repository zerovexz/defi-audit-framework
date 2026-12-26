// SPDX-License-Identifier: MIT
// Both caller and callee are loaded SBF programs; this observer does not implement their logic.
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

fn hex(bytes: &[u8]) -> String { bytes.iter().map(|v| format!("{v:02x}")).collect() }
fn snapshot(svm: &LiteSVM, keys: &[Address]) -> Value {
    Value::Array(keys.iter().map(|key| {
        let a = svm.get_account(key).unwrap();
        json!({"address":hex(key.as_ref()),"owner":hex(a.owner.as_ref()),"lamports":a.lamports,
               "executable":a.executable,"data":hex(&a.data)})
    }).collect())
}
fn failure(error: FailedTransactionMetadata) -> Value {
    let (index, code, kind) = match error.err {
        TransactionError::InstructionError(i, InstructionError::Custom(c)) => (Some(i),Some(c),"custom".to_string()),
        TransactionError::InstructionError(i, e) => (Some(i),None,format!("{e:?}")),
        e => (None,None,format!("{e:?}")),
    };
    json!({"status":"rejected","index":index,"code":code,"kind":kind,"fee":error.meta.fee,
           "compute_units":error.meta.compute_units_consumed,"logs":error.meta.logs})
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    let cases: Value = serde_json::from_slice(&std::fs::read(&args[1]).unwrap()).unwrap();
    let caller_elf = std::fs::read(&args[2]).unwrap();
    let callee_elf = std::fs::read(&args[3]).unwrap();
    let caller = Address::new_from_array([43;32]); let callee = Address::new_from_array([42;32]);
    let (pda,bump) = Address::find_program_address(&[b"vault"], &caller);
    for case in cases["cases"].as_array().unwrap() {
        let mut svm = LiteSVM::default().with_mainnet_features().with_builtins()
            .with_lamports(1_000_000_000_000_000).with_sysvars().with_feature_accounts()
            .with_sigverify(true).with_blockhash_check(true);
        svm.add_program(caller,&caller_elf).unwrap(); svm.add_program(callee,&callee_elf).unwrap();
        let payer=Keypair::new_from_array([7;32]); let authority=Keypair::new_from_array([11;32]);
        let stranger=Keypair::new_from_array([12;32]);
        let from=Address::new_from_array([21;32]); let to=Address::new_from_array([22;32]);
        let mode=case["mode"].as_str().unwrap(); let call_mode=case["call_mode"].as_u64().unwrap() as u8;
        let authority_key=if call_mode==5 && mode!="wrong-pda" {pda} else {authority.pubkey()};
        let ledger_authority=if mode=="wrong-authority" {stranger.pubkey()} else {authority_key};
        let keys=[payer.pubkey(),authority_key,stranger.pubkey(),from,to];
        for key in keys.iter().take(3) {svm.airdrop(key,1_000_000_000).unwrap();}
        for (i,key) in [from,to].iter().enumerate() {
            let mut data=b"LEDGER01".to_vec(); data.extend_from_slice(ledger_authority.as_ref());
            data.extend_from_slice(&case["balances"][i].as_u64().unwrap().to_le_bytes());
            if mode=="wrong-type" && i==0 {data[0]=0;}
            let owner=if mode=="wrong-owner" && i==0 {Address::new_from_array([99;32])} else {callee};
            svm.set_account(*key,Account{lamports:1_000_000_000,data,owner,executable:false,rent_epoch:0}).unwrap();
        }
        let missing_signer=mode=="missing-signer" || mode=="escalate-signer" || call_mode==5;
        let writable=mode!="readonly" && mode!="escalate-writable";
        let selected_callee=if mode=="wrong-callee" {stranger.pubkey()} else {callee};
        let mut instructions=vec![];
        for amount in case["amounts"].as_array().unwrap() {
            let mut data=vec![call_mode]; data.extend_from_slice(&amount.as_u64().unwrap().to_le_bytes());
            if call_mode==5 {data.push(bump);}
            if mode=="bad-framing" {data.pop();}
            let mut accounts=vec![AccountMeta::new_readonly(authority_key,!missing_signer),
                AccountMeta{pubkey:from,is_signer:false,is_writable:writable},
                AccountMeta::new(if mode=="alias" {from} else {to},false),
                AccountMeta::new_readonly(selected_callee,false)];
            if mode=="missing-account" {accounts.pop();}
            if mode=="extra-account" {accounts.push(AccountMeta::new_readonly(stranger.pubkey(),false));}
            instructions.push(Instruction{program_id:caller,accounts,data});
        }
        let mut signers=vec![&payer];if !missing_signer {signers.push(&authority);}
        let tx=Transaction::new(&signers,Message::new(&instructions,Some(&payer.pubkey())),svm.latest_blockhash());
        let before=snapshot(&svm,&keys);
        let simulation=match svm.simulate_transaction(tx.clone()) {
            Ok(info)=>json!({"status":"committed","fee":info.meta.fee,"compute_units":info.meta.compute_units_consumed,
                "logs":info.meta.logs,"post_accounts":info.post_accounts.iter().map(|(key,a)|json!({
                "address":hex(key.as_ref()),"data":hex(a.data()),"lamports":a.lamports(),
                "owner":hex(a.owner().as_ref()),"executable":a.executable()})).collect::<Vec<_>>()}),
            Err(e)=>failure(e),
        };
        let after_simulation=snapshot(&svm,&keys);
        let result=match svm.send_transaction(tx) {
            Ok(meta)=>json!({"status":"committed","fee":meta.fee,"compute_units":meta.compute_units_consumed,"logs":meta.logs}),
            Err(e)=>failure(e),
        };
        let after=snapshot(&svm,&keys);
        let recovery=if case["recovery"].as_bool().unwrap() {
            let mut data=vec![1];data.extend_from_slice(&1u64.to_le_bytes());
            let instruction=Instruction{program_id:caller,data,accounts:vec![
                AccountMeta::new_readonly(authority.pubkey(),true),AccountMeta::new(from,false),
                AccountMeta::new(to,false),AccountMeta::new_readonly(callee,false)]};
            let tx=Transaction::new(&[&payer,&authority],Message::new(&[instruction],Some(&payer.pubkey())),svm.latest_blockhash());
            let outcome=match svm.send_transaction(tx) {
                Ok(m)=>json!({"status":"committed","fee":m.fee,"compute_units":m.compute_units_consumed,"logs":m.logs}),
                Err(e)=>failure(e),
            };
            json!({"result":outcome,"after":snapshot(&svm,&keys)})
        } else {Value::Null};
        println!("{}",json!({"id":case["id"],"caller":hex(caller.as_ref()),"callee":hex(callee.as_ref()),
            "pda":hex(pda.as_ref()),"bump":bump,"before":before,"simulation":simulation,
            "after_simulation":after_simulation,"result":result,"after":after,"recovery":recovery}));
    }
}
