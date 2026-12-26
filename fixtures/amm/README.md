# Synthetic two-asset AMM accounting

The ledger starts with X = 1,000,000 and Y = 2,000,000. Each X input credits a fee bucket at floor(input × 30 / 10,000). The balance of the input increases the X reserve. The Y output is the floor-rounded constant-product quote. There are no asset transfers, liquidity providers, other markets, or price consumers in this fixture.

The independent reference uses exact rational arithmetic. It checks reserve reconciliation and quoted output separately from fee-bucket accounting. The correct ledger and the two labeled accounting controls use the same test operations. These known calibration cases are excluded from blind evaluation.
