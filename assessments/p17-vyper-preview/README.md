# Approved local Vyper share conversion

This one-file synthetic input has a nested source path and uses the reviewed share-preview-v1 interface. For a backed nonzero supply, split assets into complete units of managed backing and a remainder. Whole units credit their proportional shares and remaining units round down. A zero supply is admitted only alongside zero backing, with one-to-one initialization.

The Vyper worker uses the independently reviewed, fixed observers from Phase 16. The source and declared compiler are approved before execution. This scope covers a pure arithmetic interface. General Vyper dependencies, imports, Vault interoperability and ERC-4626 compliance remain open.
