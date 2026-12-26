# Locked native build and opt-in Clippy policy

This pilot has two project-owned library crates and one exact local path dependency. The allowed source and build metadata live in the approved manifest. Cargo resolves a locked workspace, builds twice from clean output directories, and runs an independently graded restriction lint. The selected `unwrap_used` diagnostic is deliberately seeded on a constant nonzero divisor as a benign policy contrast. The debit path propagates the checked result. This lint tests policy enforcement and source location. It supplies no accounting verdict.
