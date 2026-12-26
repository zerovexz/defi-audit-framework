# Funded epoch rewards

The fixture specifies one synthetic epoch closing at logical tick 10. Two participants can book principal before finalization. On close, each credit is floor(funding × principal / total principal). Residual units stay in the dust account. With no principal all funding stays there. Payout clears the credited balance, and closing an already finalized epoch leaves its bookkeeping intact.

The recorder runs known calibration controls for an early close and a changed rounding policy. It emits state only. The independent Python review supplies the expected values after the runner returns. The fixture models accounting only and holds no assets.
