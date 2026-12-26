// SPDX-License-Identifier: MIT
mod ledger;
use std::io::Read;

fn main() {
    let mut text = String::new();
    if std::io::stdin().read_to_string(&mut text).is_err() {
        std::process::exit(2);
    }
    let mut words = text.split_whitespace();
    let values: Option<Vec<u64>> = (0..3).map(|_| words.next()?.parse().ok()).collect();
    if words.next().is_some() || values.is_none() {
        println!("invalid");
        return;
    }
    let values = values.unwrap();
    match ledger::settle(values[0],values[1],values[2]) {
        Some((cash,reserve)) => println!("{} {}",cash,reserve),
        None => println!("rejected {} {}",values[0],values[1]),
    }
}
