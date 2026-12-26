# Bounded native batch accounting

The Go and Rust recorders implement the same versioned decimal framing. Version and case count come first. Each case declares three balances, a commit flag, a bounded number of postings and each posting's source, destination and amount. Parsing consumes the entire frame before either runtime emits a result. Balances and posting units are unsigned 64-bit integers. Values are applied in declared order to a candidate snapshot. A rejected or cancelled batch returns the original state.

The differential adapter uses only a project-owned fixed corpus and an independent table of accounting outcomes. The suite also checks rejection of malformed input without partial output. No package scripts, networking or external databases are involved.
