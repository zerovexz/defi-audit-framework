# Liquid reserve queue and funded reward cooldown

An approved operator supplies denomination eligibility and posted liquid units. Claims settle in order. The reserve keeps a floor of twenty units and preserves unpaid claims during an insufficient-liquidity condition. The independent expectation measures liquid stock, outstanding liability and order before and after the replenishment.

The reward is already funded and unlocks at an inclusive local tick. The recorder measures rejection before unlock, one successful funded claim and the resulting liability. The fixture has no token delivery, market oracle or ongoing reward schedule.
