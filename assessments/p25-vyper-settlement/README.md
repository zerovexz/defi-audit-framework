# Vyper settlement across two separately compiled components

The pinned standard-JSON source closure defines a custody ledger and a pending settlement ledger. Vyper checks the imported custody interface. The worker checks both deployable ABIs and records the two creation-code digests. Both components run in the same isolated Forge job.

Two fixture accounts hold claims for 70 and 65 whole units. Funding starts at 120 units. The first claim settles. The second remains pending when custody has only 50 units. A 30-unit funding increase clears the second claim on retry. One repeat is rejected. The portfolio verifies the actual paid balances, remaining liabilities, cash, and conservation separately.
