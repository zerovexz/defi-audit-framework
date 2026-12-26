# Loaded SBF CPI boundary profile

Owned local no-dependency SBF caller, program id `[43;32]`, invokes the existing
loaded SBF educational ledger at `[42;32]` via the upstream C CPI ABI.
Both ELFs execute in LiteSVM 0.15.2; no host builtin substitutes for either.
The account order is authority, source ledger, destination ledger, callee program.
The authority may be a transaction signer or a PDA of the caller. All runtime
account metadata and serialized data comes from the SVM, never from a host stub.

Outer data is mode:u8, amount:u64 little endian, optionally bump:u8 for PDA mode.
Mode 1 forwards exact inherited signer/writable privileges to the callee.
Mode 2 requests writable source/destination even when the caller lacks that
privilege: runtime rejection is required, with both ledger accounts unchanged.
Mode 3 requests signer authority even when the outer authority is not a signer:
runtime rejection is required, with unchanged ledger accounts.
Mode 4 invokes normally, then returns custom error 44 after successful CPI:
the whole transaction must roll back the completed inner transfer.
Mode 5 signs via invoke_signed using seeds `vault` and the supplied single-byte
bump. The authority must be exactly the PDA derived from those seeds and caller
id. A wrong authority or wrong bump cannot authorize the transfer.

Reject malformed account count/framing, unknown modes, wrong callee id and
nonexecutable callee. Do not edit the existing callee or skip its owner, type,
authority, distinct-account, checked-balance or writable/signer checks.
Native account lamports and data metadata must remain exact in C AccountInfo.
The C layouts and syscall signatures must be taken from retained Agave headers.
No custom allocator, dependencies, shared mutable Rust references or host APIs.

Each fresh case records every account's address, owner, data, lamports and
executable flag before simulation, after simulation and after actual execution.
Fees remain separate from ledger rollback. Retain complete logs, instruction
index, runtime/custom failure kind and compute units. Run successful recovery
after selected failures on the same SVM with a fresh transaction identity.
Independent expected values freeze before executing this pair of ELFs.

Anchor compilation, initialization/close/reallocation, SPL Token, Token-2022,
cluster consensus and production finality are separate capabilities. This profile
does not qualify them or resolve existing compiler/SDK notice provenance gaps.
