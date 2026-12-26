// SPDX-License-Identifier: MIT
use std::io::{self, Read, Write};

struct Transaction {
    before: [u64; 3],
    commit: bool,
    entries: Vec<[u64; 3]>,
}

fn transition(transaction: &Transaction) -> (&'static str, [u64; 3]) {
    if !transaction.commit {
        return ("cancelled", transaction.before);
    }

    fn apply(state: [u64; 3], entry: &[u64; 3]) -> Option<[u64; 3]> {
        let [source, destination, amount] = *entry;
        if source >= 3 || destination >= 3 || source == destination || amount == 0 {
            return None;
        }
        let source = source as usize;
        let destination = destination as usize;
        let mut next = state;
        next[source] = state[source].checked_sub(amount)?;
        next[destination] = state[destination].checked_add(amount)?;
        Some(next)
    }

    match transaction.entries.iter().try_fold(transaction.before, apply) {
        Some(state) => ("committed", state),
        None => ("rejected", transaction.before),
    }
}

fn parse(data: &str) -> Option<Vec<Transaction>> {
    let mut words = data.split(|c| matches!(c, ' ' | '\n' | '\r' | '\t')).filter(|word| !word.is_empty());
    let mut number = || {
        let word = words.next()?;
        if word.len() > 20 || !word.bytes().all(|byte| byte.is_ascii_digit()) {
            return None;
        }
        word.parse::<u64>().ok()
    };
    if number()? != 1 {
        return None;
    }
    let count = number()?;
    if !(1..=12).contains(&count) {
        return None;
    }
    let mut records = Vec::new();
    for _ in 0..count {
        let before = [number()?, number()?, number()?];
        let flag = number()?;
        let size = number()?;
        if flag > 1 || !(1..=8).contains(&size) {
            return None;
        }
        let mut entries = Vec::new();
        for _ in 0..size {
            entries.push([number()?, number()?, number()?]);
        }
        records.push(Transaction { before, commit: flag == 1, entries });
    }
    if words.next().is_some() {
        return None;
    }
    Some(records)
}

fn run() -> Result<(), i32> {
    let mut input = String::new();
    io::stdin().take(8193).read_to_string(&mut input).map_err(|_| 2)?;
    if input.len() > 8192 {
        return Err(2);
    }
    let records = parse(&input).ok_or(2)?;
    let mut output = io::stdout().lock();
    for record in records {
        let (outcome, [first, second, third]) = transition(&record);
        writeln!(output, "{outcome} {first} {second} {third}").map_err(|_| 3)?;
    }
    Ok(())
}

fn main() {
    if let Err(code) = run() {
        std::process::exit(code);
    }
}
