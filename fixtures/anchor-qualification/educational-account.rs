// SPDX-License-Identifier: MIT
use anchor_lang::prelude::*;
use anchor_lang::Discriminator;

#[account]
#[derive(InitSpace)]
struct EducationalBalance {
    credit: u64,
    epoch: u32,
}

declare_id!("11111111111111111111111111111111");

fn main() -> Result<()> {
    for (credit, epoch) in [(0, 0), (101, 42), (u64::MAX, u32::MAX)] {
        let balance = EducationalBalance { credit, epoch };
        let mut bytes = Vec::new();
        balance.try_serialize(&mut bytes)?;
        assert_eq!(bytes.len(), EducationalBalance::DISCRIMINATOR.len() + EducationalBalance::INIT_SPACE);
        assert!(bytes.starts_with(EducationalBalance::DISCRIMINATOR));
        let decoded = EducationalBalance::try_deserialize(&mut bytes.as_slice())?;
        assert_eq!((decoded.credit, decoded.epoch), (credit, epoch));
    }
    assert_eq!(EducationalBalance::INIT_SPACE, 12);
    println!("anchor_host_probe_passed:3");
    Ok(())
}
