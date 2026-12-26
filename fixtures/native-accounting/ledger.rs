// SPDX-License-Identifier: MIT
use std::io::{self, Read};

fn transfer(left: u64, right: u64, units: u64, commit: bool) -> (u64, u64) {
    match (commit, left.checked_sub(units), right.checked_add(units)) {
        (true, Some(next_left), Some(next_right)) => (next_left, next_right),
        _ => (left, right),
    }
}

fn run(input: &str) -> Option<String> {
    let mut output = String::new();
    let mut count = 0;
    for row in input.lines() {
        count += 1;
        if count > 16 {
            return None;
        }
        let mut fields = row.split_ascii_whitespace();
        let left = fields.next()?.parse().ok()?;
        let right = fields.next()?.parse().ok()?;
        let units = fields.next()?.parse().ok()?;
        let commit = match fields.next()? {
            "1" => true,
            "0" => false,
            _ => return None,
        };
        if fields.next().is_some() {
            return None;
        }
        let (next_left, next_right) = transfer(left, right, units, commit);
        output.push_str(&format!("{next_left} {next_right}\n"));
    }
    if count == 0 { None } else { Some(output) }
}

fn main() {
    let mut input = String::new();
    let result = io::stdin().take(16385).read_to_string(&mut input);
    if result.is_err() || input.len() > 16384 {
        std::process::exit(2);
    }
    match run(&input) {
        Some(output) => print!("{output}"),
        None => std::process::exit(2),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn commit_and_failures() {
        assert_eq!(transfer(70, 30, 15, true), (55, 45));
        assert_eq!(transfer(70, 30, 15, false), (70, 30));
        assert_eq!(transfer(1, 30, 15, true), (1, 30));
        assert_eq!(transfer(1, u64::MAX, 1, true), (1, u64::MAX));
    }

    #[test]
    fn malformed_records() {
        assert_eq!(run("4 5 1 1\n"), Some("3 6\n".to_string()));
        assert_eq!(run("4 5 1 2\n"), None);
        assert_eq!(run("4 5 1 1 extra\n"), None);
    }
}
