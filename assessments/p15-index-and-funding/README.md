# Indexed debt and bounded temporary funding

The approved rate is linear at 1,000 index units per tick. The fixed scale is 1,000,000. Debt and each checkpoint's one-quarter reserve contribution floor separately. Backward ticks cannot change state. This is a declared local model, with no utilization curve, interest compounding, or external price feed.

The separate funding fixture calls one authorized synthetic receiver. It accounts in fixed ledger units, requires principal plus a floor-rounded fee before finalizing, and preserves available balance and settlement count on rejection. No tokens or markets participate.
