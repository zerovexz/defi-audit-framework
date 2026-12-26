---- MODULE AsyncSettlement ----
EXTENDS Naturals

VARIABLES delivered, committed, next, escrow, supply, ready
vars == <<delivered, committed, next, escrow, supply, ready>>

Receipts == 1..2
Amount == [id \in Receipts |-> IF id = 1 THEN 7 ELSE 5]
Total(ids) == (IF 1 \in ids THEN 7 ELSE 0) + (IF 2 \in ids THEN 5 ELSE 0)

Init ==
    /\ committed = {}
    /\ delivered = {}
    /\ next = 1
    /\ escrow = 0
    /\ supply = 0
    /\ ready = FALSE

Commit(id) ==
    /\ id \notin committed
    /\ committed' = committed \cup {id}
    /\ escrow' = escrow + Amount[id]
    /\ UNCHANGED <<delivered, next, supply, ready>>

Recover ==
    /\ ~ready
    /\ ready' = TRUE
    /\ UNCHANGED <<delivered, committed, next, escrow, supply>>

Settle ==
    /\ ready
    /\ next \in committed
    /\ delivered' = delivered \cup {next}
    /\ supply' = supply + Amount[next]
    /\ next' = next + 1
    /\ UNCHANGED <<committed, escrow, ready>>

Next == (\E id \in Receipts: Commit(id)) \/ Recover \/ Settle
Spec == Init /\ [][Next]_vars /\ WF_vars(Recover) /\ WF_vars(Settle)

Conservation ==
    /\ delivered \subseteq committed
    /\ delivered = 1..(next - 1)
    /\ escrow = Total(committed)
    /\ supply = Total(delivered)
    /\ supply <= escrow

Recovery == (committed = Receipts) ~> (delivered = Receipts)
IncorrectNoDelivery == supply = 0
====
