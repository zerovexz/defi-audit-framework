// SPDX-License-Identifier: MIT
module Journal

sig Receipt {}
abstract sig Disposition {}
one sig Held, Cleared extends Disposition {}
one sig Journal {
    backing: Receipt -> one Disposition,
    recorded: set Receipt
}

pred reconciled {
    Journal.recorded = Journal.backing.Cleared
}

pred accepted {
    reconciled
    some Journal.recorded
    some Receipt - Journal.recorded
}

pred inconsistent {
    reconciled
    some Journal.recorded - Journal.backing.Cleared
}

pred missingReconciliation {
    some Journal.recorded - Journal.backing.Cleared
}

run accepted for exactly 2 Receipt expect 1
run inconsistent for exactly 2 Receipt expect 0
run missingReconciliation for exactly 2 Receipt expect 1
