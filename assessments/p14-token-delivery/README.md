# Delivered units and share-accounting controls

The local fixture compares wallet and vault balances with booked shares. The fee token burns a fixed floor-rounded tenth of transfer units. The rebase token doubles its scale between operations and keeps raw balances unchanged. Assets are integer units. Conflicting minimum share or receipt amounts revert the transaction and preserve prior balances, allowances and shares.

The two dependency policies are explicit. The recorder excludes intra-transfer changes to scale, arbitrary token callbacks, and deposits to insolvent pools. These cases are local accounting exercises and do not claim ERC-4626 compliance.
