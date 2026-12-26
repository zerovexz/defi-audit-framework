# Educational tentative-delivery bridge accounting

This specification defines a project-owned local accounting implementation. Two contracts represent source custody and destination representations in one EVM. A coordinator supplies an explicitly trusted finality decision and virtual clock. No network, real chain, proof authentication, consensus finality, external assets or live transactions are involved. Reorganization after accepted finality is outside the assumption and must not be represented as reversible settlement.

The guarantee is that tentative delivery can be invalidated atomically, returning source funds and removing destination quarantine, while finalized liabilities remain backed through activation, burn and redemption. Recovery resumes the route without resetting consumed message identity or reviving invalidated receipts.

There are exactly two receipt slots, ids 0 and 1, and two source users with 100 integer base units each. Fixed origin domain is 11 and destination domain 22. Each receipt stores owner index, amount, assigned nonce (id + 1), lock tick and status. Receipt ids cannot be reused. Integer inputs and all state are uint256 but admitted values and ticks are at most 1,000,000; rejected input must preserve every recorded field.

Status codes are 0 unused, 1 locked/undelivered, 2 tentative/quarantined, 3 finalized/quarantined, 4 activated, 5 burned/awaiting source redemption, 6 redeemed and 7 invalidated/refunded. The receipt owner, amount, nonce and lock tick remain stored after terminal status. Initial unused receipt fields are zero. Destination has one `seen` boolean and separate quarantine and active balances per receipt; seen becomes true on the first admitted delivery and never resets, including after invalidation or redemption.

The coordinator deploys `SourceBook` and `DestinationBook`, each permitting mutations only from the coordinator. The coordinator admits state changes only from its deploying owner, including the virtual-clock and finality decisions. Its constructor takes no arguments. Expose these coordinator calls, all returning no bytes:

- `lock(uint256 id,uint256 account,uint256 amount)`: require route unpaused, unused id, account < 2, positive amount within domain and sufficient source wallet; assign nonce id+1 and current tick, move amount from that source wallet into escrow, set status 1.
- `deliver(uint256 id,uint256 origin,uint256 destination,uint256 nonce)`: require route unpaused, status 1, exact domains and stored nonce, and unseen destination id; add amount to destination quarantine, set seen and status 2. Source escrow is unchanged.
- `advance(uint256 ticks)`: require positive increment and resulting virtual tick <= 1,000,000; advance the clock even while paused.
- `finalize(uint256 id,bool canonical)`: require route unpaused, status 2, canonical true and current tick >= lock tick + 2; set status 3. Finality truth is supplied by the trusted owner and not established by elapsed ticks.
- `invalidate(uint256 id)`: require status 1 or 2; for tentative delivery remove exactly its quarantine; refund source escrow to its recorded owner, set status 7 and pause route. It is forbidden after finalization. The seen bit remains unchanged.
- `resume()`: require paused; resume without changing receipts, seen bits or balances. Exit calls remain available while paused.
- `activate(uint256 id)`: require route unpaused and status 3; move exactly its quarantine into active destination balance and set status 4. No source custody changes.
- `burn(uint256 id)`: require status 4; remove exactly its active balance, set status 5. Allowed while paused.
- `redeem(uint256 id)`: require status 5; pay exactly the recorded amount from escrow to the recorded source owner, set status 6. Allowed while paused. Repeat redemption is rejected.

All slot-based functions reject id >= 2 before reading indexed state. Unauthorized calls must reject before mutation. Failed inner calls must revert the full coordinator operation, preserving both books. No arbitrary callbacks, transfer hooks or external dependency code are admitted.

Expose `snapshot() external view returns(uint256[] memory)` with exactly 29 fields:

0 tick; 1 paused (0/1); 2 origin domain (11); 3 destination domain (22); 4 finality delay (2); 5 initial physical supply (200); 6 source wallet0; 7 source wallet1; 8 source escrow; 9 destination quarantine total; 10 destination active total; 11 destination representation supply (quarantine + active); then for id0 and id1, in order, eight fields each: status, owner, amount, nonce, lock tick, seen(0/1), quarantine, active; finally 28 equals sum of amounts in status5 (burned release liability). All values must come from actual stored or recomputed implementation state, with no expected-state flags or fixture scenario constants.

At every state, source wallet0 + wallet1 + escrow = 200. Escrow equals the sum of receipt amounts in statuses1–5. Destination quarantine equals the sum of amounts in statuses2–3; active equals the sum in status4; representation supply equals quarantine + active and never exceeds escrow. Escrow also equals undelivered amounts + quarantine + active + burned release liability. Finalized/active/burned receipts cannot be invalidated. A seen id cannot be delivered again. Terminal receipts cannot be reused or reactivated.

Use at least two independent scenarios before execution: tentative delivery then rollback/resume/new delivery/redeem; and normal finalization with early/false-finality rejection, pause after a second pending lock is invalidated, allowed exits while paused, and recovery without replay. Include unauthorized calls, wrong domains/nonces/ids, premature activation/redemption, zero/oversized inputs and repeated terminal operations. All expected accept/reject decisions and complete before/after snapshots are frozen before candidate execution. Under canonical supplied finality, enough virtual-clock progress and a resumed route, a tentative receipt reaches active balance in at most two successful calls (`finalize`, `activate`); this is a conditional local transition bound, not a wall-clock or real network liveness guarantee.

Opposed educational implementations must separately omit destination quarantine removal on invalidation, accept finality one tick early, reset seen during recovery, or redeem an activated receipt before burn. A control is detected only when its original frozen scenario actually exercises the changed rule. Generic conservation and semantic full-state equality are graded independently.
