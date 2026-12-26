# Two-namespace storage migration

The operator upgrades a UUPS ledger holding independent policy and balance namespaces. The reviewed transition activates a reserved policy field and preserves inherited fields. An unauthorized upgrade and a repeated migration must reject. A subsequent balance update leaves the entire packed policy word intact. The recorder reads both actual storage words at the ERC-7201 locations.

The two layout witnesses declare the concrete implementation struct types so the compiler emits member offsets. The rejected-width witness is compiler-only. The comparisons and runtime observations apply to these layouts and this upgrade.

Vendored OpenZeppelin sources and the MIT license are identical to the already pinned Phase 14 closure.
