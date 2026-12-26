// SPDX-License-Identifier: MIT
// Candidate characterization only; source/build/notices equivalence remains unresolved.
// Interface: specifications/financial/advanced-token-candidate.md:5:
// "All instructions target the explicitly loaded Tokenkeg program."
// Snapshot contract, same source:7: "absent accounts have exists=false, owner=null,
// lamports=0, executable=false, data=null."
use litesvm::{types::FailedTransactionMetadata, LiteSVM};
use serde_json::{json, Value};
use solana_account::{Account, ReadableAccount};
use solana_address::Address;
use solana_instruction::{AccountMeta, Instruction};
use solana_instruction_error::InstructionError;
use solana_keypair::Keypair;
use solana_message::Message;
use solana_signer::Signer;
use solana_transaction::Transaction;
use solana_transaction_error::TransactionError;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
fn nibble(b: u8) -> u8 {
    match b {
        b'0'..=b'9' => b - b'0',
        b'a'..=b'f' => b - b'a' + 10,
        b'A'..=b'F' => b - b'A' + 10,
        _ => panic!("invalid hexadecimal byte"),
    }
}
fn unhex(s: &str) -> Vec<u8> {
    assert_eq!(s.len() % 2, 0, "odd hexadecimal length");
    s.as_bytes().chunks_exact(2).map(|p| (nibble(p[0]) << 4) | nibble(p[1])).collect()
}
fn key(value: &Value) -> Address {
    let s = value.as_str().expect("public key string");
    assert_eq!(s.len(), 64, "public key length");
    assert!(s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)));
    Address::new_from_array(unhex(s).try_into().unwrap())
}
fn base58_address(s: &str) -> Address {
    const ALPHABET: &[u8] = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
    let mut bytes = [0u8; 32];
    for ch in s.bytes() {
        let mut carry = ALPHABET.iter().position(|&v| v == ch).expect("base58 digit") as u32;
        for byte in bytes.iter_mut().rev() {
            carry += u32::from(*byte) * 58;
            *byte = (carry & 255) as u8;
            carry >>= 8;
        }
        assert_eq!(carry, 0, "base58 address overflow");
    }
    Address::new_from_array(bytes)
}
fn present(key: &Address, owner: &Address, lamports: u64, executable: bool, data: &[u8]) -> Value {
    json!({"address":hex(key.as_ref()),"exists":true,"owner":hex(owner.as_ref()),
        "lamports":lamports,"executable":executable,"data":hex(data)})
}
fn snapshot(svm: &LiteSVM, keys: &[Address]) -> Value {
    Value::Array(keys.iter().map(|key| match svm.get_account(key) {
        Some(a) => present(key, &a.owner, a.lamports, a.executable, &a.data),
        None => json!({"address":hex(key.as_ref()),"exists":false,"owner":null,
            "lamports":0,"executable":false,"data":null}),
    }).collect())
}
fn failure(error: FailedTransactionMetadata) -> Value {
    let (index, code, kind) = match error.err {
        TransactionError::InstructionError(i, InstructionError::Custom(c)) =>
            (Some(i), Some(c), "custom".to_string()),
        TransactionError::InstructionError(i, e) => (Some(i), None, format!("{e:?}")),
        e => (None, None, format!("{e:?}")),
    };
    json!({"status":"rejected","index":index,"code":code,"kind":kind,
        "fee":error.meta.fee,"compute_units":error.meta.compute_units_consumed,"logs":error.meta.logs})
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    assert_eq!(args.len(), 3, "usage: observer cases.json token.so");
    let cases: Value = serde_json::from_slice(&std::fs::read(&args[1]).unwrap()).unwrap();
    let elf = std::fs::read(&args[2]).unwrap();
    assert_eq!(cases["schema"].as_u64(), Some(1), "unsupported schema");
    let program = base58_address("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA");
    let loader = base58_address("BPFLoader2111111111111111111111111111111111");
    for scenario in cases["scenarios"].as_array().unwrap() {
        let mut svm = LiteSVM::default().with_mainnet_features().with_builtins()
            .with_lamports(1_000_000_000_000_000).with_sysvars().with_feature_accounts()
            .with_sigverify(true).with_blockhash_check(true);
        // Derived API use: upstream/litesvm-loader-blockhash-api.txt:27,29-35
        // quotes "Use `bpf_loader::id()` for BPFLoader2" and "pub fn add_program_with_loader(".
        svm.add_program_with_loader(program, &elf, loader).unwrap();
        let payer = Keypair::new_from_array([7; 32]);
        svm.airdrop(&payer.pubkey(), 1_000_000_000).unwrap();
        let mut keys = vec![payer.pubkey()];
        for account in scenario["accounts"].as_array().unwrap() {
            let address = key(&account["key"]);
            let size = usize::try_from(account["data_size"].as_u64().unwrap()).unwrap();
            svm.set_account(address, Account {
                lamports: account["lamports"].as_u64().unwrap(),
                data: vec![0; size], owner: key(&account["owner"]), executable: false, rent_epoch: 0,
            }).unwrap();
            keys.push(address);
        }
        for (number, transaction) in scenario["transactions"].as_array().unwrap().iter().enumerate() {
            // Supplied API excerpt:38: "pub fn expire_blockhash(&mut self) {"
            // and :11: "pub fn latest_blockhash(&self) -> Hash {".
            if number > 0 { svm.expire_blockhash(); }
            let signer_keys: Vec<Keypair> = transaction["signers"].as_array().unwrap().iter().map(|v| {
                let seed = v.as_u64().unwrap();
                assert!(seed == 11 || seed == 12, "unsupported signer seed");
                Keypair::new_from_array([seed as u8; 32])
            }).collect();
            let mut signers = vec![&payer];
            signers.extend(signer_keys.iter());
            let instructions: Vec<Instruction> = transaction["instructions"].as_array().unwrap()
                .iter().map(|instruction| Instruction {
                    program_id: program,
                    data: unhex(instruction["data"].as_str().unwrap()),
                    accounts: instruction["accounts"].as_array().unwrap().iter().map(|a| AccountMeta {
                        pubkey: key(&a["key"]), is_signer: a["signer"].as_bool().unwrap(),
                        is_writable: a["writable"].as_bool().unwrap(),
                    }).collect(),
                }).collect();
            let tx = Transaction::new(&signers,
                Message::new(&instructions, Some(&payer.pubkey())), svm.latest_blockhash());
            let before = snapshot(&svm, &keys);
            // Metadata API follows fixtures/advanced-sbf-cpi/harness.rs:78-88.
            let simulation = match svm.simulate_transaction(tx.clone()) {
                Ok(info) => json!({"status":"committed","fee":info.meta.fee,
                    "compute_units":info.meta.compute_units_consumed,"logs":info.meta.logs,
                    "post_accounts":info.post_accounts.iter().map(|(k,a)|
                        present(k,a.owner(),a.lamports(),a.executable(),a.data())).collect::<Vec<_>>()}),
                Err(error) => failure(error),
            };
            let after_simulation = snapshot(&svm, &keys);
            let result = match svm.send_transaction(tx) {
                Ok(meta) => json!({"status":"committed","fee":meta.fee,
                    "compute_units":meta.compute_units_consumed,"logs":meta.logs}),
                Err(error) => failure(error),
            };
            let after = snapshot(&svm, &keys);
            println!("{}", json!({"scenario":scenario["id"],"id":transaction["id"],
                "program":hex(program.as_ref()),"before":before,"simulation":simulation,
                "after_simulation":after_simulation,"result":result,"after":after}));
        }
    }
}
