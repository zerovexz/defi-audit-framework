# Composed delegated authority

Two approved parameter books use the same OpenZeppelin-backed role registry. Both check existing delegation when a request is scheduled and again when it is applied. Revocation advances the delegate epoch and invalidates earlier tickets even if the account is regranted. The controls measure two early decisions, live revocation, invalid old tickets, inclusive earliest and latest times, repeated execution, expiration, and retained values.

The selected source closure comes from OpenZeppelin Contracts 5.4.0, pinned earlier in this project. The upstream MIT notice is retained. The observed tick is a project-owned input. This package establishes a fixed local lifecycle and does not qualify deployed clocks or permission topologies beyond this registry.
