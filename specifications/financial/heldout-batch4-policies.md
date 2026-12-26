# Independently authored implementation portfolio, batch 4

Three owned educational policies, internal integer units and two participants.
No real assets or authentication guarantees. `who` is an explicit model input.
Each Book has step(who,op,amount), and snapshot returns exactly eight state slots.
Inputs who in {0,1}, op in {0,1,2}, amount in [1,100]; reject invalid or
insufficient inputs atomically. No auxiliary financial state may be omitted.

Escrow: initial wallets [100,100], cash 0, claims [0,0]. op0 deposits from own
wallet into cash and own claim. op1 pays own claim from cash into own wallet.
op2 transfers claim from self to the other participant without moving cash.
Snapshot [wallet0,wallet1,cash,claim0,claim1,0,0,0].

Credit: initial wallets [100,100], cash 200, collateral [60,90], debts [0,0].
op0 borrows cash into own wallet and increases own debt, subject to resulting
own debt <= floor(2*own collateral/3) and sufficient cash. op1 repays own debt
from own wallet into cash. op2 withdraws collateral without changing wallet/cash;
require remaining collateral enough for the same debt cap.
Snapshot [wallet0,wallet1,cash,debt0,debt1,collateral0,collateral1,0].

Rewards: initial wallets [100,100], treasury 0, credits [0,0], weights [1,1].
op0 funds from own wallet, allocating floor(amount*weight0/(weight0+weight1))
to credit0 and the remainder to credit1. op1 changes own weight to amount
in [1,9], preserving every historical credit. op2 pays own credit from treasury
into own wallet. Snapshot [wallet0,wallet1,treasury,credit0,credit1,weight0,weight1,0].

The source author received these policies in its immutable assignment, and no
old labels, source, measurements, case names or historical incident context.
Private labels and repairs are separate files, never passed to evaluating agents.
Runtime inputs are independently selected uniformly by policy family before
execution; actual observations never define expected values.
