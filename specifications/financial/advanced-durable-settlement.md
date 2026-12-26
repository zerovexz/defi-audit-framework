# Durable local two-book settlement, version 1

This is an owned educational SQLite implementation, independent of the EVM books.
It measures process crashes and restart consistency, not consensus or network finality.
Python 3 stdlib only. No network, imported code, secrets or external assets.

## State and authorization

The initial state has wallets `[100,100]`, escrow `0`, active `[0,0]`, released
`[0,0]`, receipts `{}`, clock `0`, paused `false`. Amounts are positive integers
at most 100, wallets and all balances nonnegative. Account is integer 0 or 1.
Only caller `owner` can change state. A supplied `canonical:true` is a trusted
local assertion, never a chain proof. Domain is exactly `local-v1`.

`lock(id, account, amount, domain)` debits wallet, adds escrow and a locked
receipt with account/amount/created/canonical:false/status:locked. IDs are unique,
ASCII letters/digits/hyphen, length 1..40. Reject while paused.
`attest(id, canonical)` updates a locked receipt's Boolean assertion.
`advance(ticks)` increases clock by an integer 1..100. Time is supplied.
`activate(id)` requires locked, canonical, clock>=created+2 and not paused;
sets status active and credits that account's active amount.
`refund(id)` requires locked and not canonical; sets refunded and returns escrow
to the original account wallet. This works while paused.
`redeem(id)` requires active; sets redeemed, debits active and escrow, credits
released to the original account. This works while paused.
`pause(value)` sets a Boolean pause flag. Reject unknown fields, kinds and types;
booleans are never integers. Rejected commands preserve the complete financial state.

## Request, transaction and restart contract

Each request is `{request_id,caller,operation}`. Request identity has the same
format as receipt identity. Exact duplicate requests return the original outcome
and make no additional journal entry or financial change. The same request ID
with different canonical JSON bytes is a conflict, rejected without mutation.
This includes rejected requests. All operation effects, result, request identity
and journal entry commit in ONE SQLite transaction with synchronous FULL and
WAL. Rejected outcomes may add an idempotency/journal row but cannot alter
financial state. Concurrency uses BEGIN IMMEDIATE and a bounded busy timeout.

Expose `python src/durable_settlement.py --database PATH --request JSON` (one
canonical JSON outcome to stdout) and `--inspect` (full state and journal audit).
For owned tests only accept `--crash-at before-commit|after-commit`. These call
os._exit(71|72) at the actual transaction boundary. Before-commit crash must
leave neither effects nor request identity; after-commit crash must preserve both.
The same request retried in a fresh process must settle at most once.

An outcome is `{accepted:bool,reason:string,state:full_state}`. Inspect adds
`journal_entries`, `audit_valid` and `state_sha256`. Audit must recompute a
SHA256 chain over every committed journal row, canonical request and outcome,
check request hashes, and compare last journal state to current financial state.
Fail closed on database corruption, malformed persisted JSON or unknown version.
Schema version is 1. Never open arbitrary extension libraries or execute SQL
from input. CLI filenames are owned harness inputs; source does no network I/O.

## Invariants and expected limits

At every transition sum(wallets)+escrow+sum(released)=200.
Escrow equals the total amount of locked and active receipts.
Each account's active balance equals that account's active receipts.
Each account's released balance equals that account's redeemed receipts.
Receipt immutable identity fields cannot change; settled receipts cannot settle
again. The request/outcome history is separate from receipt uniqueness.
Full state includes every receipt and both users, not aggregate conservation alone.

No claim of filesystem power-loss safety, hostile database authentication,
unbounded ledger performance, distributed consensus or EVM persistence follows.
No restore protocol is specified in version 1; durable restart and integrity
checking are separate from backup restoration.
