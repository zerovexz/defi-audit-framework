use litesvm::{types::FailedTransactionMetadata, LiteSVM};
use solana_account::ReadableAccount;
use solana_address::Address;
use solana_instruction_error::InstructionError;
use solana_keypair::Keypair;
use solana_message::Message;
use solana_signer::Signer;
use solana_system_interface::instruction::transfer;
use solana_transaction::Transaction;
use solana_transaction_error::TransactionError;

const ROLES: [&str; 3] = ["payer", "recipient", "third"];
type Snapshot = [Option<(u64, Address)>; 3];

fn snapshot(svm: &LiteSVM, keys: &[Address; 3], case: &str, phase: &str) -> Snapshot {
    let state = keys.each_ref().map(|key| {
        svm.get_account(key)
            .map(|account| (account.lamports, account.owner))
    });
    for ((role, key), account) in ROLES.iter().zip(keys).zip(&state) {
        match account {
            Some((balance, owner)) => {
                println!("account {case} {phase} {role} {key} {balance} {owner}");
            }
            None => println!("account {case} {phase} {role} {key} - -"),
        }
    }
    state
}

fn report_failure(case: &str, phase: &str, failure: &FailedTransactionMetadata) {
    let fee = failure.meta.fee;
    match &failure.err {
        TransactionError::InstructionError(index, InstructionError::Custom(code)) => {
            println!("result {case} {phase} custom {fee} {index} {code}");
        }
        TransactionError::InstructionError(index, _) => {
            println!("result {case} {phase} instruction_error {fee} {index} -");
        }
        _ => println!("result {case} {phase} transaction_error {fee} - -"),
    }
}

fn observe(svm: &mut LiteSVM, keys: &[Address; 3], case: &str, tx: Transaction) {
    let before = snapshot(svm, keys, case, "before");
    match svm.simulate_transaction(tx.clone()) {
        Ok(info) => {
            println!("result {case} simulate ok {} - -", info.meta.fee);
            // LiteSVM returns only writable accounts, in message order.
            for (key, account) in &info.post_accounts {
                let role = keys
                    .iter()
                    .position(|address| address == key)
                    .map_or("unknown", |i| ROLES[i]);
                println!(
                    "account {case} simulated {role} {key} {} {}",
                    account.lamports(),
                    account.owner()
                );
            }
        }
        Err(failure) => report_failure(case, "simulate", &failure),
    }
    let after_simulation = snapshot(svm, keys, case, "after_simulation");
    println!("unchanged {case} {}", before == after_simulation);

    match svm.send_transaction(tx) {
        Ok(meta) => println!("result {case} send ok {} - -", meta.fee),
        Err(failure) => report_failure(case, "send", &failure),
    }
    snapshot(svm, keys, case, "after_send");
}

fn main() {
    let mut svm = LiteSVM::default()
        .with_mainnet_features()
        .with_builtins()
        .with_lamports(1_000_000_000_000_000)
        .with_sysvars()
        .with_feature_accounts()
        .with_sigverify(true)
        .with_blockhash_check(true);

    let signer = Keypair::new_from_array([7; 32]);
    let payer = signer.pubkey();
    let recipient = Address::new_from_array([8; 32]);
    let third = Address::new_from_array([9; 32]);
    let keys = [payer, recipient, third];
    for key in &keys {
        svm.airdrop(key, 1_000_000_000).expect("prefunding failed");
    }

    let success = Transaction::new(
        &[&signer],
        Message::new(&[transfer(&payer, &recipient, 17)], Some(&payer)),
        svm.latest_blockhash(),
    );
    observe(&mut svm, &keys, "success", success);

    let rollback = Transaction::new(
        &[&signer],
        Message::new(
            &[
                transfer(&payer, &third, 9),
                transfer(&payer, &recipient, 2_000_000_000),
            ],
            Some(&payer),
        ),
        svm.latest_blockhash(),
    );
    observe(&mut svm, &keys, "rollback", rollback);
}
